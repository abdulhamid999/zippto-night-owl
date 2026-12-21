import pandas as pd, numpy as np, json, zipfile, io, urllib.request, hashlib
URL='https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip'
def load(path=None):
    data=open(path,'rb').read() if path else urllib.request.urlopen(URL,timeout=60).read()
    assert hashlib.sha256(data).hexdigest()=='51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e'
    z=zipfile.ZipFile(io.BytesIO(data))
    csv=lambda f:pd.read_csv(z.open(f+'.csv'))
    d,s,a,c,r=map(csv,['orders','stores','experiment_assignment','customers','cost_rider_by_hour'])
    cost=json.loads(z.read('cost_sheet.json'))
    utc=d.created_at.str.endswith('Z')
    d['ts']=pd.to_datetime(d.created_at,format='mixed',utc=True).dt.tz_localize(None)+pd.to_timedelta(utc.astype(int)*330,unit='m')
    assert d.groupby('order_id').ts.nunique().max()==1
    city=d.store_id.map(s.set_index('store_id').city)
    audit=dict(raw=len(d),utc=int(utc.sum()),city_fixes=int((d.city!=city).sum()),duplicates=int(d.order_id.duplicated().sum()))
    d['city']=city
    d=d.drop_duplicates('order_id')
    audit.update(unique=len(d),tests=int(d.is_test.sum()))
    d=d[~d.is_test]
    f=d[d.status=='REFUNDED'].set_index('order_id').gmv
    audit.update(non_test=len(d),cancelled=int((d.status=='CANCELLED').sum()),refund_rows=len(f))
    o=d[d.status=='DELIVERED'].copy()
    o['refund']=-(o.order_id+'-R').map(f).fillna(0)
    audit.update(delivered=len(o),unmatched=len(f)-int((o.refund>0).sum()))
    o['hour']=o.ts.dt.hour
    o['band']=np.where(o.hour<4,'Night','Day')
    o['week']=((o.ts-pd.Timestamp('2026-09-28')).dt.days//7)+1
    o['date']=o.ts.dt.normalize()
    o['ontime']=(o.delivered_minutes<=o.promised_minutes).astype(int)
    a=a.merge(c,on='customer_id',validate='1:1')
    a['prior']=a.customer_id.map(o[o.week<=0].customer_id.value_counts()).fillna(0)
    x=o[o.week>0].merge(a[['customer_id','experiment_group']],on='customer_id',validate='m:1')
    assert len(x)==(o.week>0).sum() and x.week.max()==8
    x['arm']=x.experiment_group
    x['revenue']=cost['gross_margin_on_goods']*(x.gmv-x.discount)+x.delivery_fee
    x['rider']=x.hour.map(r.set_index('hour').rider_cost_per_order)
    x['pack']=cost['packaging_cost_per_order']
    x['fixed']=0.
    n=x[x.hour<4]
    fee=cost['night_store_cost_per_store_per_night_inr']
    x.loc[n.index,'fixed']=fee/n.groupby(['store_id','date']).gmv.transform('size')
    empty=0
    for store in s[s.night_enabled].store_id:
        for w in range(1,9):
            idx=n.index[(n.store_id==store)&(n.week==w)]
            missing=7-n.loc[idx,'date'].nunique()
            empty+=missing
            if missing:
                if not len(idx): idx=n.index[n.store_id==store]
                x.loc[idx,'fixed']+=missing*fee/len(idx)
    audit.update(empty_nights=empty,post=len(x))
    assert np.isclose(x.fixed.sum(),fee*56*s.night_enabled.sum())
    x['cm']=x.revenue-x.rider-x.pack-x.fixed
    return x,a,audit
