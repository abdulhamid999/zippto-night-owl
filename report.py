from pathlib import Path
from model import load,pd,np
from experiment import experiment
from validation import diagnostics
import sqlite3,sys

def answers(x,a,b):
    db=sqlite3.connect(':memory:')
    x[['customer_id','city','band','refund','gmv','ontime','cm','revenue','rider','pack','fixed']].to_sql('orders',db,index=False)
    a[['customer_id','experiment_group']].to_sql('assignments',db,index=False)
    pd.DataFrame([b]).to_sql('audit',db,index=False)
    rows=[]
    for i,q in enumerate(Path('answers.sql').read_text(encoding='utf-8').splitlines(),1):
        output=pd.read_sql(q,db)
        rows.append([i,' · '.join(output.columns),'<br>'.join(' · '.join(map(str,row)) for row in output.values.tolist()),'_'+q.strip()+'_'])
    db.close()
    return pd.DataFrame(rows,columns=['Q','Fields','Result','SQLite query'])

def bonus(x,a):
    n=x[x.hour<4]
    day=x[x.hour>=4].customer_id.value_counts()
    people=a.assign(night=a.customer_id.isin(n.customer_id),day=a.customer_id.map(day).fillna(0))
    y=n.groupby('week').size()
    baseline=y.shift().rolling(4).mean()
    return people.groupby('night').agg(users=('day','size'),day_orders=('day','mean'),prior=('prior','mean')),y.tail(4).mean(),(baseline-y).abs().mean()

if __name__=='__main__':
    x,a,b=load(sys.argv[1] if len(sys.argv)>1 else None)
    tests,split,city=experiment(x,a)
    day,forecast,error=bonus(x,a)
    print(open('memo.md').read())
    print('## Audit trail\n')
    print(pd.DataFrame(b.items(),columns=['Stage or issue','Rows']).to_markdown(index=False))
    print("""
UTC rows end in Z. Add 330 minutes only to those rows. The app clock is already local. Use the store dimension for city names. Both fixes preserve raw row count. Count UTC before deduplication. Repeated IDs agree on local time. Deduplicate IDs, remove tests, exclude cancellations and attach negative refunds by stripping the -R suffix. No unmatched refunds remain. Count a refunded delivery once. Launch is 28 Sep 2026 IST. Night is [00:00,04:00). On time includes equality.

## Twelve answers

The SQLite orders table contains post-launch deliveries. The audit table retains all-period counts. Assignments includes zero-order users. Values in INR unless indicated.
""")
    print(answers(x,a,b).to_markdown(index=False).replace('_SELECT','`SELECT').replace('_WITH','`WITH').replace(';_',';`'))
    print("""
## Contribution per delivery

Apply the cost sheet literally. Revenue = 0.22 × (GMV − discount) + fee. Subtract the rider rate by local hour, INR 7 packaging and INR 2,300 per enabled store-night split over its deliveries. The full calendar contributes 896 charges totalling INR 2,060,800. Empty nights would be spread over the same store-week. Refunds reduce net GMV in Q2. The supplied revenue formula excludes refunds. Subtracting 22% of refunded value as a sensitivity lowers night contribution by another INR 2.84 per delivery.
""")
    print(x.groupby(['band','city']).agg(orders=('gmv','size'),GMV=('gmv','mean'),discount=('discount','mean'),fee=('delivery_fee','mean'),revenue=('revenue','mean'),rider=('rider','mean'),pack=('pack','mean'),fixed=('fixed','mean'),CM=('cm','mean')).to_markdown(floatfmt='.2f'))
    print(f"""
## Does removing the fee pay?

20,902 controls and 21,098 treated. Exact 50:50 split test p={split:.3f}. City balance chi-square p={city:.3f}. Prior eight-week order volume also looks balanced. These checks cannot rule out interference through shared riders or unmeasured differences.

Night outcomes use all assigned users including zeros. Delta = free minus control. Conversion is percent with a delivery, frequency is orders per assignee and AOV is GMV per order. Margin includes allocated costs. Variable excludes shared fixed costs. Two-sided normal tests and 95% intervals use independent users, with user-level ratio linearisation for AOV. Weekly tests are exploratory. Late-early compares weeks 7–8 against 1–2 within each user before comparing arms.
""")
    print(tests.to_markdown(index=False,floatfmt='.5g'))
    print(f"""
The waiver increased frequency but conversion and AOV intervals include zero. The weekly advantage shrank by 0.0222 orders/user from early to late. This is consistent with novelty, though concurrent changes could also explain it. Fixed cost allocation depends on other users’ demand, so use variable contribution for fee policy. Its decline remains clear.

## Daytime behaviour and demand

Mean post-launch daytime deliveries per assigned user and prior-period activity by observed night use
""")
    print(day.to_markdown(floatfmt='.3f'))
    print(f"""
This is an association. Prior activity and self-selection can explain differences. Randomise access to estimate incremental daytime use.

Forecast for weeks starting 23 Nov, 30 Nov, 7 Dec and 14 Dec is {forecast:,.0f} night orders each, using the last four weeks’ mean with no policy change. Rolling one-week MAE over weeks 5–8 was {error:.1f} orders. Four validation points cannot establish seasonality or four-week accuracy. Refit after fee changes.

## AI judgment

AI assisted with the pipeline, SQL, uncertainty estimates and dashboard. An initial exact-row check found only 1,133 repeats and would have missed 2,569 duplicate IDs because city and clock formats varied. Grouping by ID after clock conversion resolved this. Other checks reconcile assignment joins, refund matches and total fixed costs.
""")
    print(diagnostics(x,a).rstrip())
