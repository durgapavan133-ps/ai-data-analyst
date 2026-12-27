"""CSV analysis with an explicit, constrained natural-language query plan."""
import io, re, json, os
from typing import Literal
import pandas as pd
from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException
import httpx

class Query(BaseModel):
    operation:Literal['count','sum','mean','min','max','missing']
    column:str|None=None
    group_by:str|None=None

class Analysis(BaseModel):
    csv:str=Field(min_length=1,max_length=2_000_000)
    question:str=Field(min_length=1,max_length=500)
    use_llm:bool=False

def load_csv(text):
    df=pd.read_csv(io.StringIO(text),nrows=50001)
    if len(df)>50000 or len(df.columns)>100:
        raise ValueError('Maximum 50,000 rows and 100 columns')
    return df

def plan(question,cols):
    q=question.lower()
    def match_col(segment):
        matches=[c for c in cols if re.search(r'(?<!\w)'+re.escape(c.lower())+r'(?!\w)',segment)]
        return max(matches,key=len) if matches else None
    parts=re.split(r'\s+by\s+',q,maxsplit=1)
    group=match_col(parts[1]) if len(parts)>1 else None
    if len(parts)>1 and group is None: raise ValueError('Unknown grouping column')
    col=match_col(parts[0])
    for terms,op in [(('missing','null'),'missing'),(('average','mean'),'mean'),(('total','sum'),'sum'),(('maximum','max','highest'),'max'),(('minimum','min','lowest'),'min'),(('count','how many','number of'),'count')]:
        if any(re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)',parts[0]) for t in terms):return Query(operation=op,column=col,group_by=group)
    raise ValueError('Try count, sum, average, minimum, maximum or missing, optionally by a column.')

def llm_plan(question, cols):
    endpoint=os.getenv('LLM_CHAT_URL')
    key=os.getenv('LLM_API_KEY')
    model=os.getenv('LLM_MODEL')
    if not (endpoint and key and model):raise ValueError('LLM mode requires LLM_CHAT_URL, LLM_API_KEY and LLM_MODEL.')
    # Send only the question and column names, never CSV rows.
    prompt='Return one JSON object with operation (count,sum,mean,min,max,missing), column, group_by. No code. Column names must come from: '+json.dumps(cols)
    response=httpx.post(endpoint,headers={'Authorization':'Bearer '+key},json={'model':model,'messages':[{'role':'system','content':prompt},{'role':'user','content':question}],'temperature':0},timeout=20)
    response.raise_for_status()
    return Query.model_validate_json(response.json()['choices'][0]['message']['content'])

def execute(df,p):
    for name in (p.column,p.group_by):
        if name is not None and name not in df.columns:raise ValueError('Unknown column')
    if p.operation in ('sum','mean','min','max') and (not p.column or not pd.api.types.is_numeric_dtype(df[p.column])):
        raise ValueError('This operation requires a numeric column')
    grouped=df.groupby(p.group_by,dropna=False) if p.group_by else None
    if p.operation=='missing':
        if not p.column: return {str(k):int(v) for k,v in df.isna().sum().items()}
        if grouped is not None:return grouped[p.column].apply(lambda x:int(x.isna().sum())).rename('value').reset_index().to_dict('records')
        return int(df[p.column].isna().sum())
    if p.operation=='count':
        if grouped is not None:
            values=grouped[p.column].count() if p.column else grouped.size()
            return values.rename('value').reset_index().to_dict('records')
        return int(df[p.column].count()) if p.column else len(df)
    if grouped is not None:
        return getattr(grouped[p.column],p.operation)().rename('value').reset_index().to_dict('records')
    return float(getattr(df[p.column],p.operation)())

app=FastAPI(title='Intelligent CSV Analyst',description='Offline rule-based plans or optional configured LLM; never executes arbitrary generated code.')
@app.post('/analyze')
def analyze(a:Analysis):
    try:
        df=load_csv(a.csv)
        p=llm_plan(a.question,list(df.columns)) if a.use_llm else plan(a.question,list(df.columns))
        result=execute(df,p)
        # pandas handles NaN/NaT into JSON null in a repeatable way.
        if isinstance(result,list):result=json.loads(pd.DataFrame(result).to_json(orient='records'))
        if isinstance(result,float) and pd.isna(result):result=None
        return {'mode':'llm' if a.use_llm else 'offline','rows':len(df),'plan':p.model_dump(),'result':result}
    except (ValueError,pd.errors.ParserError) as e:raise HTTPException(422,str(e))
    except (httpx.HTTPError,KeyError,IndexError):raise HTTPException(502,'Configured LLM failed to produce a plan.')
@app.post('/profile')
def profile(a:Analysis):
    try:
        df=load_csv(a.csv)
        return {'rows':len(df),'columns':[{'name':c,'dtype':str(df[c].dtype),'missing':int(df[c].isna().sum()),'distinct':int(df[c].nunique())} for c in df]}
    except (ValueError,pd.errors.ParserError) as e:raise HTTPException(422,str(e))
