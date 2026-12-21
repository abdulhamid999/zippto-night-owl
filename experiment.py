from model import pd,np
from scipy.stats import norm,binomtest,chi2_contingency

def experiment(x,a):
    u=a.set_index('customer_id').copy()
    n=x[x.hour<4]
    g=n.groupby('customer_id')
    u['orders']=g.size()
    u['conversion']=100*(u.orders>0)
    u['basket']=g.gmv.sum()
    u['margin']=g.cm.sum()
    u['variable']=g.cm.sum()+g.fixed.sum()
    for i in range(1,9):
        u['W'+str(i)]=n[n.week==i].customer_id.value_counts()
    u=u.fillna(0)
    u['late-early']=u[['W7','W8']].mean(axis=1)-u[['W1','W2']].mean(axis=1)
    groups=[u[u.experiment_group==k] for k in ['control','free_delivery']]
    rows=[]
    for col in ['prior','conversion','orders','AOV','margin','variable']+['W'+str(i) for i in range(1,9)]+['late-early']:
        means=[];v=0
        for t in groups:
            if col=='AOV':
                m=t.basket.sum()/t.orders.sum()
                noise=(t.basket-m*t.orders)/t.orders.mean()
            else:
                m=t[col].mean()
                noise=t[col]
            means.append(m)
            v+=noise.var()/len(t)
        diff=means[1]-means[0]
        se=np.sqrt(v)
        rows.append([col,*means,diff,diff-1.96*se,diff+1.96*se,2*norm.sf(abs(diff/se))])
    return pd.DataFrame(rows,columns=['metric','control','free','delta','low','high','p']),binomtest(len(groups[0]),len(u)).pvalue,chi2_contingency(pd.crosstab(u.city,u.experiment_group))[1]
