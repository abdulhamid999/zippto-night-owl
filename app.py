import streamlit as st
from model import load
from experiment import experiment
from report import bonus

st.set_page_config(page_title='Night Owl | Zippto',layout='wide')
st.caption('Zippto   /   FINANCE     •     28 SEP — 22 NOV 2026     •     IST')
st.title('Night Owl economics')
st.markdown('**Restore the delivery fee.** Night sales cover individual deliveries but fall short of the cost of keeping stores open.')
@st.cache_resource
def data():
    x,a,b=load()
    return x,a,b,experiment(x,a)[0],bonus(x,a)
x,a,b,tests,extra=data()
st.sidebar.header('Explore deliveries')
f=x
for col,title in [('city','City'),('band','Hour band'),('week','Launch week'),('arm','Experiment group')]:
    vals=st.sidebar.multiselect(title,sorted(x[col].unique()),placeholder='All')
    if vals: f=f[f[col].isin(vals)]
if f.empty:
    st.warning('No matching deliveries. Clear a filter.')
    st.stop()
st.sidebar.caption('Night runs from midnight up to 04:00 IST. Week 1 starts 28 September. Costs stay allocated when filtering.')
counts=f.customer_id.value_counts()
for box,label,value in zip(st.columns(6),['Orders','GMV','Average basket','Margin / order','Repeat buyers','On time'],[f'{len(f):,}',f'₹{f.gmv.sum()/100000:,.2f}L',f'₹{f.gmv.mean():.2f}',f'₹{f.cm.mean():.2f}',f'{(counts>=2).mean():.1%}',f'{f.ontime.mean():.1%}']):
    box.metric(label,value)
st.caption('Repeat buyers placed at least two orders within the current selection. GMV is gross. L = lakh.')
overview,detail,trial,ask,report=st.tabs(['Performance','Store detail','Experiment','Ask the data','Full report'])
def summary(d,key):
    return d.groupby(key).agg(Orders=('gmv','size'),GMV=('gmv','sum'),AOV=('gmv','mean'),Refunds=('refund','sum'),Revenue=('revenue','sum'),Riders=('rider','sum'),Packaging=('pack','sum'),Overhead=('fixed','sum'),Contribution=('cm','sum'),Per_order=('cm','mean')).round(2)
with overview:
    left,right=st.columns(2)
    left.subheader('Contribution per order · ₹')
    left.bar_chart(f.groupby(['city','band']).cm.mean().unstack(),stack=False,color=None)
    right.subheader('Orders by launch week')
    right.line_chart(f.groupby(['week','band']).size().unstack())
    st.dataframe(summary(f,['city','band']),width='stretch')
    st.caption('Full network · unchanged policy')
    st.write(f'Night forecast for each of the next four weeks: {extra[1]:,.0f} orders. Rolling one-week mean absolute error: {extra[2]:.1f}.')
with detail:
    store=st.selectbox('Store',sorted(f.store_id.unique()))
    unit=f[f.store_id==store]
    st.dataframe(summary(unit,'date'),width='stretch')
    day=st.selectbox('Trading date',sorted(unit.date.dt.strftime('%Y-%m-%d').unique()))
    st.dataframe(summary(unit[unit.date==day],'hour'),width='stretch')
with trial:
    st.subheader('All 42,000 assigned users')
    st.write('Full sample regardless of filters. Free minus control with 95% intervals. W1–W8 show orders per assigned user.')
    st.line_chart(tests.set_index('metric').loc['W1':'W8',['control','free']])
    st.dataframe(tests,width='stretch')
with ask:
    st.caption('Rule-based questions over the current filters. Try “margin by city”, “refunds by week” or “orders by hour”.')
    q=st.text_input('Ask a question').lower()
    if q:
        key=next((k for k in ['hour','city','week','band','arm','store'] if k in q),'city')
        metric=next((v for k,v in {'margin':'Per_order','refund':'Refunds','aov':'AOV','orders':'Orders','gmv':'GMV','contribution':'Contribution','revenue':'Revenue'}.items() if k in q),None)
        if metric:
            st.write(metric+' by '+key)
            st.dataframe(summary(f,'store_id' if key=='store' else key)[[metric]].sort_values(metric,ascending=False))
        else: st.info('Supported metrics: orders, GMV, AOV, revenue, refunds, margin per order and total contribution.')
with report:
    st.caption('Full study · independent of filters')
    st.markdown(open('REPORT.md').read().replace('<br>',' / '))
