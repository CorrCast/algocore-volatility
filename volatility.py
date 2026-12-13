"""AlgoCore Volatility | VX daily research replay. Python 3.10+."""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def inputs(path=None):
    if not path:
        rng = np.random.default_rng(601)
        dates = pd.bdate_range('2010-01-04',periods=3363)
        moves = rng.multivariate_normal([.0002,0],[[.00012,-.00028],[-.00028,.0018]],len(dates))
        d = pd.DataFrame(moves,index=dates,columns=['SPY','VX'])
        d['Expiry'] = (np.arange(len(d))%21==12).astype(int)
        return d,None
    if path.lower().endswith('.csv'):
        return pd.read_csv(path,index_col='Date',parse_dates=['Date']),None
    with pd.ExcelFile(path,engine='openpyxl') as file:
        cache = file.parse('Volatility Exposure',usecols='A:P').dropna(subset=['Date']).set_index('Date')
        data = pd.DataFrame(index=cache.index)
        for name in ['SPY','VX']:
            source = file.parse(name,header=None if name=='VX' else 0,usecols='A:E',index_col=0)
            close = source.iloc[:,3].astype(float)
            data[name] = close.pct_change(fill_method=None).reindex(data.index)
        calendar = file.parse('Expiry Dates',header=None).iloc[:,0]
        data['Expiry'] = data.index.isin(pd.to_datetime(calendar,format="mixed",errors='coerce')).astype(int)
        return data,cache


def replay(d):
    if len(d)<20 or d.index.has_duplicates or not d.index.is_monotonic_increasing:
        raise ValueError('At least 20 unique ascending dates required')
    if not np.isfinite(d[['VX','SPY']].values).all() or not d.Expiry.isin([0,1]).all():
        raise ValueError('Provide finite returns and binary expiry flags')
    prior = d[['SPY','VX']].shift().rolling(6).min()
    passed = (5*prior.SPY >= prior.VX) & (d.Expiry==0)
    passed.iloc[:18] = False
    raw = d.VX.copy()
    raw.iloc[:9] = 0
    factors = 1+raw
    factors.iloc[8] = 100.
    level = factors.cumprod()
    median = level.rolling(8).median().shift()
    overlay = passed & (level.shift()>median) & ~np.isclose(level.shift(),median,rtol=1e-12,atol=0)
    out = pd.DataFrame({'Expiry':d.Expiry,'SPY minimum x5':5*prior.SPY,
        'VX minimum':prior.VX,'Prior VX level':level.shift(),'Prior median':median,
        'Base held':passed.astype(int),'Overlay held':overlay.astype(int),
        'VX':raw,'Base':raw*passed,'Overlay':raw*overlay})
    out = out.iloc[8:].copy()
    out.index.name = 'Date'
    for name in ['VX','Base','Overlay']:
        v = 100*(1+out[name]).cumprod()
        out[name+' index'] = v
        out[name+' DD'] = v/v.cummax()-1
    return out


def verify(d,o,cache):
    if cache is not None:
        for j,name in [(2,'SPY'),(3,'VX')]:
            np.testing.assert_allclose(d[name],cache.iloc[:,j-1],rtol=0,atol=1e-10)
        # Preserve the saved Excel path separately, never use it to select trades.
        o['Workbook'] = cache.iloc[8:,11].fillna(0.).astype(float)
        different = (o.Workbook-o.Overlay).abs()>1e-10
        ties = np.isclose(o['Prior VX level'],o['Prior median'],rtol=1e-12,atol=0)
        assert not (different & ~ties).any()
        print("Near-tie differences",o.index[different].tolist())
        o['Workbook index'] = 100*(1+o.Workbook).cumprod()
        o['Workbook DD'] = o['Workbook index']/o['Workbook index'].cummax()-1
        for col,key,start in [(6,'Base',10),(10,'Base index',0),(11,'VX index',0),
                              (13,'Workbook index',3),(15,'Workbook DD',3)]:
            np.testing.assert_allclose(o[key].iloc[start:],cache.iloc[8+start:,col-1],rtol=0,atol=1e-7)
    assert not o.loc[o.Expiry==1,'Base held'].any()
    assert (o['Overlay held']<=o['Base held']).all()
    shock = d.copy()
    shock.iloc[-1,shock.columns.get_loc('VX')] += .1
    assert replay(shock)['Overlay held'].equals(o['Overlay held'])


def summarize(o):
    rows = []
    names = ['VX','Base','Overlay'] + (['Workbook'] if 'Workbook' in o else [])
    for name in names:
        end = o[name+' index'].iloc[-1]
        rows.append([name,end,end/100-1,(end/100)**(365.25/(o.index[-1]-o.index[0]).days)-1,
                     o[name+' DD'].min(),o[name].iloc[1:].std()*np.sqrt(252)])
    stats = pd.DataFrame(rows,columns=['Series','End','Return','CAGR','Max DD','Volatility']).set_index('Series')
    annual = (1+o[names]).groupby(o.index.year).prod()-1
    costs = {}
    for name in ['Base','Overlay']:
        change = o[name+' held'].diff().abs().fillna(0)
        costs[name] = {bp: (1+o[name]-change*bp/10000).prod()-1 for bp in (0,5,10,20)}
    return stats,annual,pd.DataFrame(costs).rename_axis('One-way bp')


def export(o,stats,annual,costs,label):
    navy,teal,gold = '#1B3550','#007B73','#BC5D22'
    fig,axes = plt.subplots(2,2,figsize=(14,8))
    fig.subplots_adjust(top=.79,left=.075,right=.96,bottom=.13,wspace=.23,hspace=.54)
    fig.text(.06,.925,'AlgoCore Volatility   /   VX exposure',fontsize=25,weight='bold',color=navy)
    fig.text(.06,.86,f'{label}    •    {o.index[0]:%d %b %Y} – {o.index[-1]:%d %b %Y}    •    DAILY SIMULATION',color=teal,weight='bold')
    a,b,c,d = axes.flat
    for ax,title in zip(axes.flat,['Growth of 100','Drawdown from peak (%)','Calendar returns (%)','Sessions invested by year (%)']):
        ax.set_title(title,loc='left',weight='bold',color=navy,pad=10)
        ax.spines[:].set_visible(False)
        ax.grid(axis='y',alpha=.2)
        ax.tick_params(length=0,labelsize=9)
    for name,color,offset in [('VX',navy,0),('Base',gold,-.2),('Overlay',teal,.2)]:
        a.plot(o.index,o[name+' index'],color=color,label=name,lw=1.4)
        b.plot(o.index,o[name+' DD']*100,color=color,lw=1.25)
        if name!='VX':
            c.bar(annual.index+offset,100*annual[name],width=.39,color=color)
            h = o[name+' held'].iloc[1:]
            d.bar(annual.index+offset,h.groupby(h.index.year).mean()*100,width=.39,color=color)
    a.legend(frameon=False,ncol=3,loc='upper left')
    for ax in [c,d]:
        ax.set_xticks(annual.index,[str(y)[-2:] for y in annual.index])
    fig.text(.06,.038,'VX is the compounded input series. The first and last years may be partial. Gross results exclude trading costs and collateral yield.',color=navy)
    fig.savefig('volatility.png',dpi=150)
    plt.close(fig)
    with pd.ExcelWriter('Volatility_Review.xlsx',engine='xlsxwriter',datetime_format='yyyy-mm-dd') as writer:
        for name,frame in [('Summary',stats),('Annual',annual),('Costs',costs),('Daily',o)]:
            frame.to_excel(writer,sheet_name=name)
            sheet=writer.sheets[name]
            sheet.freeze_panes(1,1)
            sheet.set_column(0,0,18)
            for j,col in enumerate(frame.columns,1):
                fmt='#,##0.00' if col.endswith(('index','held')) or col in ['End','Expiry','Prior VX level','Prior median'] else '0.00%'
                sheet.set_column(j,j,19,writer.book.add_format({'num_format':fmt}))
            if name=='Summary':
                sheet.write('A6',label)
                sheet.write('A7','Gross results. Costs shows cumulative returns with one-way exposure change charges.')
                sheet.insert_image('A9','volatility.png',{'x_scale':.5,'y_scale':.5})
    o.to_csv('daily.csv')


if __name__=='__main__':
    path = sys.argv[1] if len(sys.argv)>1 else None
    data,cache=inputs(path)
    output=replay(data)
    verify(data,output,cache)
    stats,annual,costs=summarize(output)
    print(stats,annual,costs,sep='\n')
    export(output,stats,annual,costs,'LOCAL DATA' if path else 'SYNTHETIC DEMO')
