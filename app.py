from pathlib import Path
import os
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
    x,a,b=load(os.getenv('ZIPPTO_ZIP'))
    return x,a,b,experiment(x,a)[0],bonus(x,a)
x,a,b,tests,extra=data()
st.sidebar.header('Explore deliveries')
def reset():
    for key in ('city','band','week','arm','store','date','hour'):
        st.session_state.pop(key, None)

st.sidebar.button('Reset filters', on_click=reset)
f=x
for col,title in [('city','City'),('band','Hour band'),('week','Launch week'),('arm','Experiment group')]:
    vals=st.sidebar.multiselect(title,sorted(x[col].unique()),placeholder='All',key=col)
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
    result=d.groupby(key).agg(Orders=('gmv','size'),GMV=('gmv','sum'),AOV=('gmv','mean'),Refunds=('refund','sum'),Revenue=('revenue','sum'),Riders=('rider','sum'),Packaging=('pack','sum'),Overhead=('fixed','sum'),Contribution=('cm','sum'),Per_order=('cm','mean')).round(2)
    result['On time %'] = (100*d.groupby(key).ontime.mean()).round(2)
    buyers = d.groupby(key).customer_id.value_counts()
    result['Repeat %'] = (100*buyers.ge(2).groupby(level=list(range(buyers.index.nlevels-1))).mean()).round(2)
    return result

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
    st.subheader('From store to hour')
    st.caption('All four sidebar filters apply. Repeat and on-time rates are recalculated within each row. Times are IST.')
    stores = summary(f,'store_id').sort_values('Per_order')
    st.dataframe(stores,width='stretch')
    store=st.selectbox('Store',stores.index.tolist(),key='store')
    unit=f[f.store_id==store]
    st.caption(f'{unit.city.iloc[0]} · {len(unit):,} deliveries in this selection')
    st.dataframe(summary(unit,'date'),width='stretch')
    days=unit.date.dt.strftime('%Y-%m-%d')
    day=st.selectbox('Trading date',sorted(days.unique()),key='date')
    daily=unit[days==day]
    hours=summary(daily,'hour')
    st.dataframe(hours,width='stretch')
    hour=st.selectbox('Hour starting (IST)',hours.index.tolist(),key='hour',
                      format_func=lambda h: f'{h:02d}:00')
    chosen=daily[daily.hour==hour]
    parts=chosen[['revenue','rider','pack','fixed']].mean()
    st.markdown(f'**{len(chosen)} deliveries · ₹{chosen.cm.mean():,.2f} contribution per order**')
    st.caption(f'Average revenue ₹{parts.revenue:.2f} less rider ₹{parts.rider:.2f}, packaging ₹{parts.pack:.2f} and store cost ₹{parts.fixed:.2f}. Figures rounded separately.')
    export=summary(unit,['date','hour'])
    st.download_button('Download store hours (CSV)', export.to_csv().encode('utf-8'),
                       file_name=f'{store}-hours.csv', mime='text/csv')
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
    st.markdown(Path('REPORT.md').read_text(encoding='utf-8').replace('<br>',' / '))
