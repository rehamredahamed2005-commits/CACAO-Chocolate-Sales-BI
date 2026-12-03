from pathlib import Path
import re
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Cacao | Sales Intelligence", page_icon="🍫", layout="wide", initial_sidebar_state="expanded")

# Distinctive visual identity: editorial cocoa / ivory / copper palette.
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');
:root{--cocoa:#392016;--cocoa2:#5a3021;--copper:#bd7749;--cream:#f7f1e8;--paper:#fffdf9;--muted:#8c796c;}
.stApp{background:var(--cream);color:var(--cocoa);font-family:'DM Sans',sans-serif}
.block-container{padding-top:1.7rem;padding-bottom:2rem;max-width:1500px}
[data-testid="stSidebar"]{background:#2f1b14}
[data-testid="stSidebar"] *{color:#f8eee2!important}
[data-testid="stMetric"]{background:var(--paper);border:1px solid #eadbca;border-radius:15px;padding:17px 18px;box-shadow:0 4px 18px #4a2b1710}
[data-testid="stMetricLabel"]{color:#8c796c!important;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.08em}
[data-testid="stMetricValue"]{color:#392016!important;font-weight:700}
[data-testid="stMetricDelta"]{font-size:12px}
h1,h2,h3{font-family:'Playfair Display',serif!important;color:#392016!important}
.hero{background:linear-gradient(110deg,#321b13 0%,#5b3020 70%,#8b5030 100%);padding:28px 32px;border-radius:20px;color:#fff8ef;margin-bottom:20px;box-shadow:0 10px 30px #43251620}
.hero h1{color:#fff8ef!important;font-size:38px;margin:0 0 4px 0}
.hero p{color:#ead7c5;margin:0;font-size:14px}
.eyebrow{color:#dba77b;font-size:11px;letter-spacing:.2em;text-transform:uppercase;font-weight:700;margin-bottom:8px}
.section-label{font-size:11px;letter-spacing:.15em;text-transform:uppercase;color:#a36a43;font-weight:700;margin:10px 0 4px}
.insight{background:#fffdf9;border-left:4px solid #bd7749;padding:13px 16px;border-radius:9px;margin:8px 0;color:#523629}
div[data-testid="stTabs"] button{font-weight:700}
.stDownloadButton button{background:#4b2a1d;color:#fff;border:0;border-radius:9px}
</style>
""", unsafe_allow_html=True)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "raw"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---------- helpers ----------
def key(s): return re.sub(r'[^a-z0-9]', '', str(s).lower())
@st.cache_data
def load_csv(file):
    try: return pd.read_csv(file, low_memory=False)
    except UnicodeDecodeError:
        file.seek(0); return pd.read_csv(file, encoding='latin1', low_memory=False)
def col(df, aliases):
    lookup={key(c):c for c in df.columns}
    for a in aliases:
        if key(a) in lookup: return lookup[key(a)]
    for c in df.columns:
        if any(key(a) in key(c) for a in aliases): return c
    return Nonesss
def num(s):
    return pd.to_numeric(s.astype(str).str.replace(r'[$£€,\s]', '', regex=True).str.replace(',', '', regex=False), errors='coerce')
def read_tables(files):
    out={}
    for f in files: out[Path(f.name).stem.lower()] = load_csv(f)
    return out
@st.cache_data
def discover_local():
    return {p.stem.lower():pd.read_csv(p,low_memory=False) for p in DATA_DIR.glob('*.csv')}
def choose_table(tables, token):
    for n,d in tables.items():
        if token in n: return d
    return None

def build_fact(tables):
    """Join known dataset dimensions to the transaction table, using explicit ID keys."""
    sales=choose_table(tables,'sales')
    if sales is None:
        # Single pre-joined CSV fallback
        if len(tables)==1: return next(iter(tables.values())).copy(), 'uploaded_flat_file', []
        raise ValueError("Couldn't find the sales transaction table. Name it sales.csv and upload again.")
    fact=sales.copy(); joined=[]
    specs=[('products',['product_id']),('stores',['store_id']),('customers',['customer_id']),('calendar',['calendar_id','date_id','date_key'])]
    for dim_name, keys in specs:
        dim=choose_table(tables,dim_name)
        if dim is None: continue
        fk=next((c for c in fact.columns if key(c) in [key(x) for x in keys]),None)
        dk=next((c for c in dim.columns if key(c) in [key(x) for x in keys]),None)
        if fk is None or dk is None:
            # Calendar commonly links directly by date.
            if dim_name=='calendar':
                fk=col(fact,['order_date','sale_date','date']); dk=col(dim,['date','calendar_date','full_date'])
        if fk and dk:
            before=len(fact)
            fact=fact.merge(dim,on=fk if fk==dk else None,how='left',suffixes=('',f'_{dim_name}')) if fk==dk else fact.merge(dim,left_on=fk,right_on=dk,how='left',suffixes=('',f'_{dim_name}'))
            # Prevent an accidental row explosion from duplicate dimension keys.
            if len(fact)>before*1.02:
                fact=fact.iloc[:0]
                raise ValueError(f"Joining {dim_name} increased transaction rows. Check duplicate key values in {dim_name}.")
            joined.append(dim_name)
    return fact,'sales',joined

def enrich(df):
    d=df.copy()
    mapping={
      'date': ['order_date','sale_date','transaction_date','date','calendar_date','full_date'],
      'revenue':['revenue','sales_amount','total_sales','total_revenue','amount','net_sales'],
      'profit':['profit','gross_profit','net_profit'],
      'cost':['cost','total_cost','cost_amount'],
      'quantity':['quantity','qty','units_sold','boxes_sold','units','boxes'],
      'order':['sale_id','order_id','transaction_id','invoice_id'],
      'product':['product_name','product','product_id'],
      'category':['category','product_category','chocolate_type'],
      'brand':['brand','brand_name'],
      'country':['country','market','region'],
      'store_type':['store_type','channel','store_category'],
      'customer':['customer_id','customer_name'],
      'age':['age','customer_age'],
      'gender':['gender'],
      'loyalty':['loyalty_status','loyalty_tier','customer_segment','loyalty_member'],
      'discount':['discount','discount_pct','discount_percentage']}
    c={k:col(d,v) for k,v in mapping.items()}
    for k in ['revenue','profit','cost','quantity','discount','age']:
        if c[k]: d['_'+k]=num(d[c[k]])
        else: d['_'+k]=np.nan
    if c['profit'] is None and c['cost'] and c['revenue']:
        d['_profit']=d['_revenue']-d['_cost']
    d['_date']=pd.to_datetime(d[c['date']],errors='coerce',dayfirst=True) if c['date'] else pd.NaT
    for k in ['product','category','brand','country','store_type','customer','gender','loyalty']:
        d['_'+k]=d[c[k]].astype(str).replace({'nan':'Unknown','None':'Unknown'}) if c[k] else 'Not available'
    d['_order']=d[c['order']].astype(str) if c['order'] else d.index.astype(str)
    d['_discount']=d['_discount'].fillna(0)
    if c['loyalty'] == 'loyalty_member':
        d['_loyalty'] = d['_loyalty'].map({
            '1': 'Loyalty Member',
            '0': 'Non-Member'
        }).fillna('Unknown')
    d['_margin']=np.where(d['_revenue']>0,d['_profit']/d['_revenue']*100,np.nan)
    return d,c

# ---------- load data ----------
with st.sidebar:
    st.markdown("<div class='eyebrow'>CACAO INTELLIGENCE</div><h2 style='color:#fff!important;margin-top:0'>Control panel</h2>",unsafe_allow_html=True)
    uploads=st.file_uploader('Upload dataset CSV files',type=['csv'],accept_multiple_files=True,help='Upload sales.csv, products.csv, stores.csv, customers.csv and calendar.csv together.')
    st.caption('Or copy the CSV files into data/raw and refresh the app.')
    st.markdown('---')
    page=st.radio('Explore dashboard',['Executive Overview','Product Intelligence','Customer & Store Insights','Data Quality'],label_visibility='collapsed')

tables=read_tables(uploads) if uploads else discover_local()
if not tables:
    st.markdown("""<div class='hero'><div class='eyebrow'>CHOCOLATE SALES • 2023—2024</div><h1>Know your sales.<br>Shape your next move.</h1><p>A decision-focused business intelligence workspace for chocolate retail.</p></div>""",unsafe_allow_html=True)
    st.warning('Upload the five Kaggle CSV files to populate the dashboard.')
    st.markdown('**Required files:** `sales.csv`, `products.csv`, `stores.csv`, `customers.csv`, `calendar.csv`.')
    st.markdown('Download the source dataset from the [Kaggle dataset page](https://www.kaggle.com/datasets/ssssws/chocolate-sales-dataset-2023-2024).')
    st.stop()
try:
    joined,fact_name,joined_dims=build_fact(tables)
    data,detected=enrich(joined)
except Exception as e:
    st.error(str(e)); st.write('Available tables and columns:')
    for n,d in tables.items(): st.write(f'**{n}**',list(d.columns))
    st.stop()
if data['_revenue'].notna().sum()==0:
    st.error('Revenue column was not detected. Please check the sales.csv headers.')
    st.write(list(data.columns)); st.stop()

# Filters
with st.sidebar:
    st.markdown('### Refine results')
    if data['_date'].notna().any():
        dmin=data['_date'].min().date(); dmax=data['_date'].max().date()
        date_range=st.date_input('Order date',value=(dmin,dmax),min_value=dmin,max_value=dmax)
    else: date_range=None
    def multi(label,series):
        opts=sorted(series.dropna().astype(str).unique().tolist())
        return st.multiselect(label,opts)
    countries=multi('Country',data['_country'])
    categories=multi('Chocolate category',data['_category'])
    brands=multi('Brand',data['_brand'])
    channels=multi('Store type',data['_store_type'])
    loyalties=multi('Loyalty status',data['_loyalty'])

f=data.copy()
if date_range and isinstance(date_range,(tuple,list)) and len(date_range)==2 and f['_date'].notna().any():
    f=f[f['_date'].dt.date.between(date_range[0],date_range[1])]
for selected,k in [(countries,'_country'),(categories,'_category'),(brands,'_brand'),(channels,'_store_type'),(loyalties,'_loyalty')]:
    if selected: f=f[f[k].astype(str).isin(selected)]

# ---------- header ----------
st.markdown("""<div class='hero'><div class='eyebrow'>CHOCOLATE SALES • BUSINESS INTELLIGENCE</div><h1>From cocoa to commerce.</h1><p>Performance intelligence across products, markets, stores and customers · 2023–2024</p></div>""",unsafe_allow_html=True)
st.markdown(f"<div class='section-label'>{page} &nbsp; / &nbsp; {len(f):,} transactions in current view</div>",unsafe_allow_html=True)

# Previous period comparison
previous_f = data.copy()

if date_range and isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    period_days = (date_range[1] - date_range[0]).days + 1
    previous_end = date_range[0] - pd.Timedelta(days=1)
    previous_start = previous_end - pd.Timedelta(days=period_days - 1)

    previous_f = previous_f[
        previous_f['_date'].dt.date.between(previous_start, previous_end)
    ]

    for selected, k in [
        (countries, '_country'),
        (categories, '_category'),
        (brands, '_brand'),
        (channels, '_store_type'),
        (loyalties, '_loyalty')
    ]:
        if selected:
            previous_f = previous_f[
                previous_f[k].astype(str).isin(selected)
            ]

    prev_revenue = previous_f['_revenue'].sum()
    prev_profit = previous_f['_profit'].sum()
    prev_orders = previous_f['_order'].nunique()
    prev_qty = previous_f['_quantity'].sum()

    prev_margin = (
        prev_profit / prev_revenue * 100
        if prev_revenue > 0 else None
    )
else:
    prev_revenue = prev_profit = prev_orders = prev_qty = None
    prev_margin = None

revenue = f['_revenue'].sum()
profit = f['_profit'].sum()
orders = f['_order'].nunique()
qty = f['_quantity'].sum()
margin = profit / revenue * 100 if revenue else None
def pct_delta(current, previous):
    if previous is None or previous == 0:
        return None
    change = (current - previous) / abs(previous) * 100
    return f"{change:+.1f}% vs previous period"
if page == 'Executive Overview':
    m = st.columns(5)

    m[0].metric(
        'Gross revenue',
        f'${revenue:,.0f}',
        delta=pct_delta(revenue, prev_revenue)
    )

    m[1].metric(
        'Profit',
        f'${profit:,.0f}',
        delta=pct_delta(profit, prev_profit)
    )

    m[2].metric(
        'Transactions',
        f'{orders:,}',
        delta=pct_delta(orders, prev_orders)
    )

    m[3].metric(
        'Units sold',
        f'{qty:,.0f}',
        delta=pct_delta(qty, prev_qty)
    )

    m[4].metric(
        'Profit margin',
        f'{margin:.1f}%' if margin is not None else 'N/A',
        delta=pct_delta(margin, prev_margin)
    )
    a,b=st.columns([1.55,1])
    with a:
        st.subheader('Revenue trajectory')
        t=f.dropna(subset=['_date']).copy()
        if len(t):
            t['Month']=t['_date'].dt.to_period('M').dt.to_timestamp()
            monthly=t.groupby('Month',as_index=False)['_revenue'].sum()
            fig=px.area(monthly,x='Month',y='_revenue',markers=True)
            fig.update_traces(line_color='#9b5b36',fillcolor='rgba(189,119,73,.16)',line_width=3)
            fig.update_layout(height=330,margin=dict(l=5,r=5,t=10,b=5),paper_bgcolor='#fffdf9',plot_bgcolor='#fffdf9',xaxis_title='',yaxis_title='Revenue',font_color='#523629')
            st.plotly_chart(fig,use_container_width=True)
        else: st.info('Date field not available in this upload.')
    with b:
        st.subheader('Where revenue comes from')
        g=f.groupby('_category',as_index=False)['_revenue'].sum().sort_values('_revenue',ascending=False)
        fig=px.pie(g,names='_category',values='_revenue',hole=.66,color_discrete_sequence=['#5b3020','#bd7749','#d9ae82','#8d9a78','#b9a9a0'])
        fig.update_layout(height=330,margin=dict(l=0,r=0,t=10,b=5),paper_bgcolor='#fffdf9',legend_title_text='')
        st.plotly_chart(fig,use_container_width=True)
    a,b=st.columns(2)
    with a:
        st.subheader('Markets ranked by revenue')
        g=f.groupby('_country',as_index=False)['_revenue'].sum().sort_values('_revenue',ascending=True).tail(10)
        fig=px.bar(g,x='_revenue',y='_country',orientation='h',text_auto='.2s',color_discrete_sequence=['#9b5b36'])
        fig.update_layout(height=320,margin=dict(l=5,r=5,t=5,b=5),paper_bgcolor='#fffdf9',plot_bgcolor='#fffdf9',xaxis_title='Revenue',yaxis_title='')
        st.plotly_chart(fig,use_container_width=True)
    with b:
        st.subheader('Sales channel mix')
        g=f.groupby('_store_type',as_index=False)['_revenue'].sum().sort_values('_revenue',ascending=False)
        fig=px.bar(g,x='_store_type',y='_revenue',color='_store_type',color_discrete_sequence=['#5b3020','#bd7749','#d9ae82','#8d9a78'])
        fig.update_layout(height=320,showlegend=False,margin=dict(l=5,r=5,t=5,b=5),paper_bgcolor='#fffdf9',plot_bgcolor='#fffdf9',xaxis_title='',yaxis_title='Revenue')
        st.plotly_chart(fig,use_container_width=True)
    st.subheader('What the numbers are saying')
    insights=[]
    for k,label in [('_country','leading market'),('_category','leading category'),('_brand','leading brand'),('_store_type','leading channel')]:
        s=f.groupby(k)['_revenue'].sum().sort_values(ascending=False)
        if len(s) and s.index[0]!='Not available': insights.append(f"**{label.title()}:** {s.index[0]} contributes ${s.iloc[0]:,.0f} in revenue.")
    if len(f) and f['_date'].notna().any():
        mt=f.dropna(subset=['_date']).groupby(f.dropna(subset=['_date'])['_date'].dt.to_period('M'))['_revenue'].sum()
        if len(mt): insights.append(f"**Strongest month:** {mt.idxmax()} with ${mt.max():,.0f} revenue.")
    for s in insights: st.markdown(f"<div class='insight'>{s}</div>",unsafe_allow_html=True)

elif page=='Product Intelligence':
    m=st.columns(4); m[0].metric('Revenue',f'${revenue:,.0f}'); m[1].metric('Units sold',f'{qty:,.0f}' if pd.notna(qty) else 'N/A'); m[2].metric('Products',f[f'_product'] .nunique()); m[3].metric('Brands',f['_brand'].nunique())
    a,b=st.columns(2)
    with a:
        st.subheader('Top 12 products')
        g=f.groupby('_product',as_index=False).agg(Revenue=('_revenue','sum'),Units=('_quantity','sum')).sort_values('Revenue',ascending=False).head(12)
        fig=px.bar(g,x='Revenue',y='_product',orientation='h',hover_data=['Units'],color_discrete_sequence=['#9b5b36'])
        fig.update_layout(height=430,yaxis={'categoryorder':'total ascending'},paper_bgcolor='#fffdf9',plot_bgcolor='#fffdf9',margin=dict(l=5,r=5,t=5,b=5))
        st.plotly_chart(fig,use_container_width=True)
    with b:
        st.subheader('Brand performance')
        g=f.groupby('_brand',as_index=False)['_revenue'].sum().sort_values('_revenue',ascending=False).head(12)
        fig=px.bar(g,x='_brand',y='_revenue',color_discrete_sequence=['#bd7749'])
        fig.update_layout(height=430,paper_bgcolor='#fffdf9',plot_bgcolor='#fffdf9',xaxis_title='',yaxis_title='Revenue',margin=dict(l=5,r=5,t=5,b=5))
        st.plotly_chart(fig,use_container_width=True)
    st.subheader('Product portfolio table')
    g=f.groupby(['_product','_category','_brand'],as_index=False).agg(Revenue=('_revenue','sum'),Profit=('_profit','sum'),Units=('_quantity','sum'))
    g['Profit Margin %']=np.where(g['Revenue']!=0,g['Profit']/g['Revenue']*100,np.nan)
    st.dataframe(g.sort_values('Revenue',ascending=False),use_container_width=True,height=360)

elif page=='Customer & Store Insights':
    m=st.columns(4); m[0].metric('Unique customers',f'{customers:,.0f}' if pd.notna(customers) else 'N/A'); m[1].metric('Transactions',f'{orders:,}'); m[2].metric('Average order value',f'${revenue/orders:,.2f}' if orders else '$0'); m[3].metric('Profit',f'${profit:,.0f}' if pd.notna(profit) else 'N/A')
    a,b=st.columns(2)
    with a:
        st.subheader('Customer loyalty mix')
        g=f.groupby('_loyalty',as_index=False)['_revenue'].sum().sort_values('_revenue',ascending=False)
        fig=px.pie(g,names='_loyalty',values='_revenue',hole=.55,color_discrete_sequence=['#5b3020','#bd7749','#d9ae82','#8d9a78'])
        fig.update_layout(height=350,paper_bgcolor='#fffdf9',margin=dict(l=0,r=0,t=5,b=5))
        st.plotly_chart(fig,use_container_width=True)
    with b:
        st.subheader('Revenue by store format')
        g=f.groupby('_store_type',as_index=False).agg(Revenue=('_revenue','sum'),Transactions=('_order','nunique'))
        fig=px.scatter(g,x='Transactions',y='Revenue',size='Revenue',color='_store_type',text='_store_type',color_discrete_sequence=['#5b3020','#bd7749','#d9ae82','#8d9a78'])
        fig.update_layout(height=350,paper_bgcolor='#fffdf9',plot_bgcolor='#fffdf9',showlegend=False,margin=dict(l=5,r=5,t=5,b=5))
        st.plotly_chart(fig,use_container_width=True)
    a,b=st.columns(2)
    with a:
        st.subheader('Customer age profile')
        if f['_age'].notna().any():
            age=f.dropna(subset=['_age']).copy(); age['Age band']=pd.cut(age['_age'],[0,18,25,35,45,55,65,100],labels=['Under 18','18–25','26–35','36–45','46–55','56–65','65+'])
            g=age.groupby('Age band',observed=False)['_revenue'].sum().reset_index()
            st.plotly_chart(px.bar(g,x='Age band',y='_revenue',color_discrete_sequence=['#9b5b36']),use_container_width=True)
        else: st.info('No age field detected in the customer table.')
    with b:
        st.subheader('Revenue by gender')
        g=f.groupby('_gender',as_index=False)['_revenue'].sum()
        st.plotly_chart(px.bar(g,x='_gender',y='_revenue',color_discrete_sequence=['#bd7749']),use_container_width=True)

else:
    st.subheader('Dataset health check')
    quality=[]
    for n,d in tables.items():
        quality.append({'Table':n,'Rows':len(d),'Columns':len(d.columns),'Duplicate rows':int(d.duplicated().sum()),'Missing cells':int(d.isna().sum().sum())})
    st.dataframe(pd.DataFrame(quality),use_container_width=True)
    st.subheader('Detected model')
    st.write(f'**Transaction table:** `{fact_name}`')
    st.write(f'**Dimensions joined:** {", ".join(joined_dims) if joined_dims else "No dimension tables joined"}')
    st.write('**Detected fields:**')
    st.json({k:(str(v) if v else None) for k,v in detected.items()})
    st.subheader('Missing values in the current transaction view')
    missing=(data.isna().mean()*100).sort_values(ascending=False).head(20).reset_index()
    missing.columns=['Column','Missing %']
    st.plotly_chart(px.bar(missing,x='Missing %',y='Column',orientation='h',color_discrete_sequence=['#bd7749']),use_container_width=True)

st.markdown('---')
with st.expander('View filtered transaction records'):
    st.dataframe(f.drop(columns=[c for c in f.columns if c.startswith('_')],errors='ignore'),use_container_width=True,height=320)
st.download_button('Download filtered transactions · CSV',f.drop(columns=[c for c in f.columns if c.startswith('_')],errors='ignore').to_csv(index=False).encode('utf-8-sig'),'chocolate_sales_filtered.csv','text/csv')
st.caption('CACAO Sales Intelligence · Built with Python, Pandas, Streamlit and Plotly. Profit is shown only when supplied or derivable from revenue and cost.')
