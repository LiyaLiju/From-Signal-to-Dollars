import React, { useState, useEffect, useMemo } from 'react';
import Chart from './components/Chart.jsx';
import DataTable from './components/DataTable.jsx';
import { formatValue } from './lib/format.js';

const VIEWS = [['overview','MONITOR'],['company','SECURITY'],['compare','COMPARE'],['datasets','DATA LIBRARY'],['quality','DATA QUALITY']];
const COLORS = ['#ffcc00','#00ccff','#ff8c00','#00ff66','#ff66cc','#ffffff'];
const n = value => Number(value ?? 0).toLocaleString('en-US');
const pct = value => value == null ? '—' : `${(Number(value) * 100).toFixed(2)}%`;
function url(path, values = {}) {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key,value]) => { if (value !== '' && value != null && value !== false) params.set(key, value === true ? '1' : String(value)); });
  return `${path}${params.size ? '?' + params.toString() : ''}`;
}
function useData(path) {
  const [state,setState] = useState({ data:null, loading:true, error:null });
  const [retry,setRetry] = useState(0);
  useEffect(() => {
    if (!path) { setState({ data:null, loading:false, error:null }); return; }
    const controller = new AbortController();
    setState({ data:null, loading:true, error:null });
    fetch(path, { signal:controller.signal }).then(async res => {
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || `Request failed (${res.status})`);
      return payload;
    }).then(data => setState({ data, loading:false, error:null })).catch(error => {
      if (error.name !== 'AbortError') setState({ data:null, loading:false, error:error.message });
    });
    return () => controller.abort();
  },[path,retry]);
  return { ...state, retry:() => setRetry(v=>v+1) };
}
function useDebounced(value, delay=200) { const [v,set] = useState(value); useEffect(()=>{const id=setTimeout(()=>set(value),delay);return()=>clearTimeout(id);},[value,delay]);return v; }
function Loading({text='Reading local data…'}) { return <div className="loading"><span className="loader"/>{text}</div>; }
function ErrorNotice({state}) { return <div className="error-notice"><span>{state.error}</span><button onClick={state.retry}>Retry</button></div>; }
function Panel({title,tag,actions,children,className=''}) { return <section className={`panel ${className}`}><div className="panel-heading"><div><span className="panel-marker"/>{title}{tag&&<span className="panel-tag">{tag}</span>}</div><div className="panel-actions">{actions}</div></div>{children}</section>; }
function Stat({label,value,detail,tone}) { return <div className="stat"><div className="eyebrow">{label}</div><div className={`stat-value ${tone||''}`}>{value}</div><div className="stat-detail">{detail}</div></div>; }
function ScopeNote({dataset}) { return <div className="scope-note">{dataset?.columns?.some(c=>c.key==='company_id') ? 'Company records · filters use publication dates where applicable' : 'Universe-wide series · company and sector filters do not apply'}</div>; }

function SourceInspector({selection,onClose,onCompany}) {
  useEffect(()=>{if(!selection)return;const handler=e=>{if(e.key==='Escape')onClose();};document.addEventListener('keydown',handler);return()=>document.removeEventListener('keydown',handler);},[selection,onClose]);
  if (!selection) return null;
  const source = selection.source || selection.row;
  return <div className="modal-backdrop" onClick={onClose}><section role="dialog" aria-modal="true" aria-label="Source observation" className="source-modal" onClick={e=>e.stopPropagation()}>
    <div className="panel-heading"><span>OBSERVATION INSPECTOR</span><button autoFocus onClick={onClose} aria-label="Close observation">✕</button></div>
    <div className="modal-body"><div className="eyebrow">{selection.dataset || selection.series || 'Original record'}</div><h2>{source?.company_id || selection.date || 'Source observation'}</h2>
    {source ? <dl className="record-list">{Object.entries(source).map(([k,v])=><React.Fragment key={k}><dt>{k}</dt><dd>{v==null||v===''?<span className="muted">Missing / not applicable</span>:String(v)}</dd></React.Fragment>)}</dl> : <p>{selection.missing?'No observation was supplied for this month. The chart leaves a gap.':'This is a derived index baseline of 100 before the first return in this window. It has no source CSV row.'}</p>}
    {selection.value!=null&&<div className="derived-note">Plotted value: <strong>{String(selection.value)}</strong>{selection.transform==='index'?' · cumulative total-return index, rebased to 100':''}</div>}
    {source?.company_id&&<button className="primary" onClick={()=>{onCompany(source.company_id);onClose();}}>Explore {source.company_id} →</button>}</div>
  </section></div>;
}

function DataBrowser({dataset,scope,company='',onInspect,compact=false}) {
  const [search,setSearch]=useState(''); const query=useDebounced(search);
  const [offset,setOffset]=useState(0); const [sort,setSort]=useState(''); const [direction,setDirection]=useState('desc');
  const [limit,setLimit]=useState(compact?20:50);
  const parameters={start:scope.start,asof:scope.asof,sector:scope.sector,benchmark_only:scope.benchmarkOnly,company_id:company,search:query,sort,direction};
  const filterKey=JSON.stringify(parameters);
  useEffect(()=>setOffset(0),[filterKey,limit,dataset.id]);
  useEffect(()=>{setSort('');setSearch('');},[dataset.id]);
  const state=useData(url(`/api/table/${dataset.id}`,{...parameters,offset,limit}));
  return <Panel title="SOURCE RECORDS" tag={dataset.id+'.csv'} actions={<a className="button-link" href={url(`/api/export/${dataset.id}`,parameters)}>↓ Export CSV</a>}>
    <div className="table-controls"><label className="search-field"><span>⌕</span><input aria-label="Search source records" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search every column…"/></label><span className="muted">{state.data?n(state.data.total):'…'} matching records</span><label className="rows-control">Rows <select aria-label="Rows per page" value={limit} onChange={e=>setLimit(+e.target.value)}>{[20,50,100,250].map(v=><option key={v}>{v}</option>)}</select></label></div>
    {state.error?<ErrorNotice state={state}/>:state.loading?<Loading/>:<DataTable columns={state.data.columns || dataset.columns} rows={state.data.rows} sort={sort} direction={direction} onSort={key=>{setSort(key);setDirection(sort===key&&direction==='asc'?'desc':'asc');setOffset(0);}} onRowClick={row=>onInspect({row,dataset:dataset.id+'.csv'})} compact={compact}/>}
    <div className="table-footer"><span>Original fields · click a row to inspect exact values</span><div><button disabled={offset===0||state.loading} onClick={()=>setOffset(Math.max(0,offset-limit))} aria-label="Previous page">←</button><span>{state.data?.total?`${n(offset+1)}–${n(Math.min(offset+limit,state.data.total))}`:'0'} / {n(state.data?.total)}</span><button disabled={state.loading||offset+limit>=(state.data?.total||0)} onClick={()=>setOffset(offset+limit)} aria-label="Next page">→</button></div></div>
  </Panel>;
}

function SeriesPanel({datasets,datasetId,setDatasetId,metric,setMetric,companies,scope,onInspect,title='HISTORICAL SERIES',allowDataset=true,defaultIndex=true}) {
  const dataset=datasets.find(d=>d.id===datasetId)||datasets[0];
  const [kind,setKind]=useState('line'); const [index,setIndex]=useState(defaultIndex);
  const isReturn=['returns','benchmark_returns'].includes(dataset.id)&&['ret','bench_ret'].includes(metric);
  const actualMetric=dataset.metrics?.includes(metric)?metric:dataset.defaultMetric;
  const hasCompany=dataset.columns.some(c=>c.key==='company_id');
  const state=useData(actualMetric?url('/api/series',{dataset:dataset.id,metric:actualMetric,companies:hasCompany?companies.join(','):'',start:scope.start,asof:scope.asof,transform:isReturn&&index?'index':'raw'}):null);
  const metadata=dataset.columns.find(c=>c.key===actualMetric);
  const unit=isReturn&&index?'index':metadata?.unit||state.data?.unit||'number';
  return <Panel title={title} tag={isReturn&&index?'TOTAL RETURN INDEX':metadata?.label}>
    <div className="chart-controls">
      {allowDataset&&<label>Dataset<select aria-label="Chart dataset" value={dataset.id} onChange={e=>{const d=datasets.find(x=>x.id===e.target.value);setDatasetId(d.id);setMetric(d.defaultMetric);}}>{datasets.filter(d=>d.metrics?.length).map(d=><option value={d.id} key={d.id}>{d.name}</option>)}</select></label>}
      <label>Metric<select aria-label="Chart metric" value={actualMetric||''} onChange={e=>setMetric(e.target.value)}>{dataset.metrics?.map(key=><option key={key} value={key}>{dataset.columns.find(c=>c.key===key)?.label||key}</option>)}</select></label>
      <div className="segmented" aria-label="Chart type"><button className={kind==='line'?'active':''} onClick={()=>setKind('line')}>Line</button><button className={kind==='bar'?'active':''} onClick={()=>setKind('bar')}>Bars</button></div>
      {isReturn&&<div className="segmented"><button className={index?'active':''} onClick={()=>setIndex(true)}>Index 100</button><button className={!index?'active':''} onClick={()=>setIndex(false)}>Monthly %</button></div>}
    </div>
    {state.error?<ErrorNotice state={state}/>:state.loading?<Loading/>:!actualMetric?<div className="empty">Choose a numeric field to chart.</div>:<Chart series={(state.data?.series||[]).map((s,i)=>({...s,color:COLORS[i%COLORS.length]}))} unit={unit} kind={kind} height={260} title={metadata?.label||'Historical series'} onPointSelect={(point,series)=>onInspect({...point,series:series.name,dataset:dataset.id+'.csv',transform:isReturn&&index?'index':'raw'})}/>}
    <div className="chart-caption"><span>{isReturn&&index?'Growth of 100 with dividends · rebased at the start of this window':dataset.id==='fundamentals'?'Quarterly figures plotted on publication dates · amounts in $ millions':dataset.description}</span><span>Drag to zoom · click to inspect</span></div>
  </Panel>;
}

function CompanyView({meta,company,scope,onInspect,initialDataset='returns'}) {
  const [datasetId,setDatasetId]=useState(initialDataset); const [metric,setMetric]=useState(meta.datasets.find(d=>d.id===initialDataset)?.defaultMetric||'ret');
  useEffect(()=>{setDatasetId(initialDataset);setMetric(meta.datasets.find(d=>d.id===initialDataset)?.defaultMetric||'ret');},[initialDataset]);
  const state=useData(url(`/api/company/${company}`,{asof:scope.asof}));
  const selected=meta.datasets.find(d=>d.id===datasetId);
  const data=state.data; const latest=data?.latest||{};
  return <>
    <div className="view-heading"><div><div className="eyebrow">SECURITY DESCRIPTOR</div><h1>{company}<span className="title-detail">{data?.sector||'Loading company…'}</span></h1></div><span className="outline-badge">{state.loading?'LOADING':data?.benchmarkWeight>0?'BENCHMARK MEMBER':'OUTSIDE BENCHMARK'}</span></div>
    {state.error&&<ErrorNotice state={state}/>}
    <div className="stats-row"><Stat label="Latest monthly return" value={pct(latest.returns?.ret)} detail={latest.returns?.date||'No available return'} tone={(latest.returns?.ret||0)>=0?'positive':'negative'}/><Stat label="Market capitalization" value={latest.market_cap?.market_cap!=null?`$${n(Math.round(latest.market_cap.market_cap))}m`:'—'} detail={latest.market_cap?.date||'$ millions'}/><Stat label="Benchmark weight" value={state.loading?'—':pct(data?.benchmarkWeight||0)} detail={data?.benchmarkWeight>0?data?.benchmarkDate:'Not a current member'}/><Stat label="Daily dollar volume" value={latest.liquidity?.adv_usd_m!=null?`$${Number(latest.liquidity.adv_usd_m).toFixed(2)}m`:'—'} detail={latest.liquidity?.date||'Average daily volume'}/></div>
    <div className="company-layout"><div className="company-main"><SeriesPanel datasets={meta.datasets} datasetId={datasetId} setDatasetId={setDatasetId} metric={metric} setMetric={setMetric} companies={[company]} scope={scope} onInspect={onInspect}/></div><Panel title="COMPANY SNAPSHOT" className="snapshot"><div className="snapshot-body"><dl><dt>Company ID</dt><dd>{company}</dd><dt>Sector</dt><dd>{data?.sector||'—'}</dd><dt>First listed</dt><dd>{data?.ipo_date||'—'}</dd><dt>Visible through</dt><dd>{scope.asof}</dd><dt>Analysts</dt><dd>{latest.estimates?.n_analysts??'—'}</dd><dt>Estimate date</dt><dd>{latest.estimates?.date||'—'}</dd><dt>Forward earnings</dt><dd>{latest.estimates?.earnings_forecast_12m==null?'—':`$${n(Math.round(latest.estimates.earnings_forecast_12m))}m`}</dd><dt>Web traffic index</dt><dd>{latest.alt_data?.web_traffic_index==null?'Not covered':Number(latest.alt_data.web_traffic_index).toFixed(2)}</dd><dt>Traffic date</dt><dd>{latest.alt_data?.date||'—'}</dd></dl>{data?.delisting&&<div className="event-note">Delisted · {data.delisting.delist_reason}<br/>{data.delisting.date}</div>}<div className="snapshot-divider"/><div className="eyebrow">AVAILABLE RECORDS</div><div className="record-counts">{meta.datasets.filter(d=>d.columns.some(c=>c.key==='company_id')).map(d=><button key={d.id} className={d.id===datasetId?'selected':''} onClick={()=>{if(d.metrics?.length){setDatasetId(d.id);setMetric(d.defaultMetric);}}} disabled={!d.metrics?.length}><span>{d.name}</span><b>{n(data?.counts?.[d.id])}</b></button>)}</div></div></Panel></div>
    <DataBrowser dataset={selected} scope={{...scope,sector:'',benchmarkOnly:false}} company={company} onInspect={onInspect} compact/>
  </>;
}

function DatasetView({meta,scope,company,onInspect,onCompany}) {
  const [id,setId]=useState('returns'); const [metric,setMetric]=useState('ret'); const [companyScope,setCompanyScope]=useState('all'); const [showChart,setShowChart]=useState(false);
  const dataset=meta.datasets.find(d=>d.id===id);
  const hasCompany=dataset.columns.some(c=>c.key==='company_id');
  function selectDataset(id){const d=meta.datasets.find(d=>d.id===id);setId(id);setMetric(d.defaultMetric);}
  return <>
    <div className="view-heading"><div><div className="eyebrow">COMPLETE SOURCE LIBRARY</div><h1>DATA LIBRARY <span className="title-detail">10 SOURCE TABLES</span></h1></div><span className="outline-badge">{n(meta.totalRows)} RECORDS</span></div>
    <div className="dataset-grid">{meta.datasets.map((d,i)=><button className={`dataset-card ${id===d.id?'active':''}`} key={d.id} onClick={()=>selectDataset(d.id)}><span className="dataset-number">{String(i+1).padStart(2,'0')}</span><span><strong>{d.name}</strong><small>{n(d.rowCount)} records</small></span><span className="dataset-arrow">↗</span></button>)}</div>
    <Panel title={dataset.name.toUpperCase()} tag={dataset.id+'.csv'} actions={dataset.metrics?.length?<button onClick={()=>setShowChart(!showChart)}>{showChart?'Hide':'Show'} chart</button>:null}>
      <div className="dataset-summary"><div><p>{dataset.description}</p><div className="dataset-meta"><span>{dataset.minDate||'Static'} — {dataset.maxDate||'company reference'}</span><span>{dataset.columns.length} fields</span><span>{n(dataset.companyCount)} companies</span></div></div>{hasCompany&&<label>Company scope<select aria-label="Dataset company scope" value={companyScope} onChange={e=>setCompanyScope(e.target.value)}><option value="all">All companies</option><option value="selected">Selected: {company}</option></select></label>}</div>
      <div className="schema-strip">{dataset.columns.map(c=><span key={c.key} title={`${c.label} · ${c.type}${c.unit?' · '+c.unit:''}`}>{c.key}<small>{c.unit||c.type}</small></span>)}</div>
    </Panel>
    {showChart&&dataset.metrics?.length>0&&<><div className="inline-note">{hasCompany?`Chart shows ${company}. The table below follows its company-scope selector.`:'Chart shows the universe-wide series.'}</div><SeriesPanel datasets={meta.datasets} datasetId={id} setDatasetId={selectDataset} metric={metric} setMetric={setMetric} companies={[company]} scope={scope} onInspect={onInspect} allowDataset={false}/></>}
    <ScopeNote dataset={dataset}/><DataBrowser key={id} dataset={dataset} scope={scope} company={hasCompany&&companyScope==='selected'?company:''} onInspect={onInspect}/>
  </>;
}

function CompareView({meta,companies,scope,selected,onInspect}) {
  const [chosen,setChosen]=useState([selected]); const [add,setAdd]=useState(''); const [metric,setMetric]=useState('ret'); const [datasetId,setDatasetId]=useState('returns'); const [includeBenchmark,setIncludeBenchmark]=useState(true);
  const ids=chosen.length?chosen:[selected];
  const state=useData(url('/api/series',{dataset:datasetId,metric,companies:ids.join(','),start:scope.start,asof:scope.asof,transform:datasetId==='returns'&&metric==='ret'?'index':'raw'}));
  const benchmark=useData(datasetId==='returns'&&metric==='ret'&&includeBenchmark?url('/api/series',{dataset:'benchmark_returns',metric:'bench_ret',start:scope.start,asof:scope.asof,transform:'index'}):null);
  const dataset=meta.datasets.find(d=>d.id===datasetId);
  const series=[...(state.data?.series||[]),...(benchmark.data?.series||[])].map((s,i)=>({...s,name:s.name||s.id,color:COLORS[i%COLORS.length]}));
  function addCompany(id){if(id&&!chosen.includes(id)&&chosen.length<5)setChosen([...chosen,id]);setAdd('');}
  return <>
    <div className="view-heading"><div><div className="eyebrow">SIDE-BY-SIDE RESEARCH</div><h1>RELATIVE PERFORMANCE</h1></div><span className="outline-badge">UP TO 5 COMPANIES</span></div>
    <Panel title="COMPARISON UNIVERSE"><div className="comparison-selector"><select aria-label="Add company to comparison" value={add} onChange={e=>addCompany(e.target.value)} disabled={chosen.length>=5}><option value="">+ Add a company</option>{companies.filter(c=>!chosen.includes(c.company_id)).map(c=><option key={c.company_id} value={c.company_id}>{c.company_id} · {c.sector}</option>)}</select><button onClick={()=>addCompany(selected)} disabled={chosen.includes(selected)||chosen.length>=5}>+ {selected}</button><div className="compare-chips">{chosen.map((id,i)=><button key={id} style={{'--chip-color':COLORS[i]}} onClick={()=>setChosen(chosen.filter(c=>c!==id))} disabled={chosen.length===1} title={`Remove ${id}`}>● {id} <span>×</span></button>)}</div></div></Panel>
    <Panel title="COMPARATIVE HISTORY" tag={datasetId==='returns'&&metric==='ret'?'REBASED TO 100':dataset.name}>
      <div className="chart-controls"><label>Dataset<select aria-label="Comparison dataset" value={datasetId} onChange={e=>{const d=meta.datasets.find(x=>x.id===e.target.value);setDatasetId(d.id);setMetric(d.defaultMetric);}}>{meta.datasets.filter(d=>d.metrics?.length&&d.columns.some(c=>c.key==='company_id')).map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label><label>Metric<select aria-label="Comparison metric" value={metric} onChange={e=>setMetric(e.target.value)}>{dataset.metrics.map(key=><option key={key} value={key}>{dataset.columns.find(c=>c.key===key)?.label||key}</option>)}</select></label>{datasetId==='returns'&&metric==='ret'&&<label className="checkbox-label"><input type="checkbox" checked={includeBenchmark} onChange={e=>setIncludeBenchmark(e.target.checked)}/> Include benchmark</label>}</div>
      {state.error?<ErrorNotice state={state}/>:state.loading?<Loading/>:<Chart series={series} unit={datasetId==='returns'&&metric==='ret'?'index':dataset.columns.find(c=>c.key===metric)?.unit||'number'} height={340} onPointSelect={(point,s)=>onInspect({...point,series:s.name,dataset:s.id?.includes('benchmark')?'benchmark_returns.csv':dataset.id+'.csv'})}/>}
      {benchmark.error&&<ErrorNotice state={benchmark}/>}
      <div className="chart-caption">{datasetId==='returns'&&metric==='ret'?'Each company starts at 100 before its first observed return in the selected window. Different listing dates can produce different starting dates.':'Values use original units. Fundamentals are aligned by publication date.'}</div>
    </Panel>
    <div className="info-grid"><div><span className="eyebrow">COMMON CONTEXT</span><p>The date window applies to every series. A company with no observations in that period is shown as unavailable.</p></div><div><span className="eyebrow">SOURCE TRANSPARENCY</span><p>Click any observation to inspect the exact input row. Hover values never replace the original data.</p></div></div>
  </>;
}

function Overview({meta,scope,onDataset,onCompany,companies,onInspect}) {
  const state=useData(url('/api/overview',{asof:scope.asof}));
  const [metric,setMetric]=useState('bench_ret');
  const data=state.data;
  const sectors=data?.sectors||[];
  const leaders=[...companies].filter(c=>c.benchmark_weight>0).sort((a,b)=>(b.market_cap||0)-(a.market_cap||0));
  return <>
    <div className="view-heading"><h1>US EQUITY MONITOR <span className="title-detail">/ CAP-WEIGHTED UNIVERSE</span></h1><span className="outline-badge">HISTORICAL · {data?.month||scope.asof}</span></div>
    <div className="stats-row"><Stat label="UNIVERSE" value={n(meta.companyCount)} detail="Companies in source"/><Stat label="BENCHMARK" value={data?n(data.counts.benchmarkMembers):'…'} detail="Members at selected date"/><Stat label="SOURCE RECORDS" value={n(meta.totalRows)} detail="10 original datasets"/><Stat label="BENCHMARK / 1M" value={pct(data?.latestBenchmarkReturn)} detail={data?.month||'No observation'} tone={(data?.latestBenchmarkReturn||0)>=0?'positive':'negative'}/></div>
    <div className="overview-charts"><SeriesPanel datasets={meta.datasets} datasetId="benchmark_returns" setDatasetId={()=>{}} metric={metric} setMetric={setMetric} companies={[]} scope={scope} onInspect={onInspect} allowDataset={false} title="GP / BENCHMARK HISTORY"/><Panel title="SECT / SECTOR MONITOR" tag="WEIGHT / 1M RETURN"><div className="snapshot-table"><table><thead><tr><th>Sector</th><th>Weight</th><th>1M return</th></tr></thead><tbody>{sectors.map(s=><tr key={s.sector}><td>{s.sector}</td><td>{pct(s.weight)}</td><td className={(s.ret||0)>=0?'positive':'negative'}>{pct(s.ret)}</td></tr>)}</tbody></table></div>{state.loading&&<Loading/>}{state.error&&<ErrorNotice state={state}/>}<div className="chart-caption">Returns use prior-month constituents. Weights are month-end.</div></Panel></div>
    <div className="overview-bottom"><Panel title="MEMB / LARGEST CONSTITUENTS" tag="FILTERED UNIVERSE" actions={<button onClick={()=>onCompany(leaders[0]?.company_id||'C0812')}>DES →</button>}><div className="snapshot-table"><table><thead><tr><th>Security</th><th>Sector</th><th>Mkt cap / $m</th><th>1M %</th><th>Weight</th></tr></thead><tbody>{leaders.slice(0,12).map(c=><tr key={c.company_id} onClick={()=>onCompany(c.company_id)} tabIndex={0} onKeyDown={e=>e.key==='Enter'&&onCompany(c.company_id)}><td className="accent">{c.company_id}</td><td>{c.sector}</td><td>{n(Math.round(c.market_cap))}</td><td className={(c.ret||0)>=0?'positive':'negative'}>{pct(c.ret)}</td><td>{pct(c.benchmark_weight)}</td></tr>)}</tbody></table></div>{!leaders.length&&!state.loading&&<div className="empty">No benchmark constituents match this selection.</div>}</Panel><Panel title="HEAT / SECTOR PERFORMANCE" tag="MONTHLY TOTAL RETURN"><div className="sector-heatmap">{sectors.map(s=>{const positive=(s.ret||0)>=0;const intensity=Math.min(1,Math.abs(s.ret||0)/.15);return <div key={s.sector} className="heatmap-tile" title={`${s.sector}: ${pct(s.ret)} monthly return; ${pct(s.weight)} current benchmark weight`} style={{background:s.ret==null?'#161616':positive?`rgb(0,${Math.round(45+intensity*65)},${Math.round(14+intensity*15)})`:`rgb(${Math.round(65+intensity*75)},${Math.round(9+intensity*10)},8)`}}><span className="heatmap-name">{s.sector}</span><strong className="heatmap-value">{s.ret==null?'—':(s.ret>=0?'+':'')+pct(s.ret)}</strong><small className="heatmap-weight">WT {pct(s.weight)}</small></div>;})}</div><div className="chart-caption">Color = sector return · WT = current benchmark weight</div></Panel></div>
    <div className="overview-detail-grid"><Panel title="DATA / SOURCE INVENTORY" actions={<button onClick={onDataset}>OPEN LIBRARY →</button>}><div className="inventory-list">{meta.datasets.map(d=><div key={d.id}><span>{d.id}.csv</span><span>{n(d.rowCount)}<small> rows</small></span></div>)}</div></Panel><Panel title="COV / BENCHMARK COVERAGE" tag={data?.month}><div className="snapshot-table coverage-table"><table><thead><tr><th>Dataset</th><th>Covered</th><th>Members</th><th>Coverage</th></tr></thead><tbody>{(data?.coverage||[]).map(c=><tr key={c.dataset}><td>{c.dataset}</td><td>{n(c.count)}</td><td>{n(c.total)}</td><td className={c.count===c.total?'positive':'accent'}>{c.total?pct(c.count/c.total):'—'}</td></tr>)}</tbody></table></div><div className="chart-caption">Fundamentals: at least one published report. Missing coverage is not zero.</div><div className="inventory-list">{(data?.delistings||[]).map(d=><div key={d.reason}><span>Delisted / {d.reason}</span><span>{n(d.count)}</span></div>)}</div></Panel></div>
  </>;
}

function QualityView({meta,onInspect}) {
  const state=useData('/api/quality');
  if(state.loading)return <Loading text="Auditing all ten datasets…"/>;
  if(state.error)return <ErrorNotice state={state}/>;
  const data=state.data;
  const datasets=Array.isArray(data.datasets)?data.datasets:Object.entries(data.datasets||{}).map(([id,d])=>({id,...d}));
  const anomalies=(data.anomalies||data.anomalyExamples||[]).map(a=>a.row?({...a.row,anomaly:a.type,flagged_field:a.field}):a);
  return <>
    <div className="view-heading"><div><div className="eyebrow">SOURCE INTEGRITY & COVERAGE</div><h1>DATA INTEGRITY</h1></div><span className="outline-badge">FULL ARCHIVE AUDIT</span></div>
    <div className="info-grid quality-intro"><div><span className="eyebrow">ORIGINAL VALUES ARE PRESERVED</span><p>Missing values stay missing. Anomaly flags identify records to investigate; they do not silently correct or remove values.</p></div><div><span className="eyebrow">COVERAGE IS PART OF THE DATA</span><p>Missing traffic means no coverage. New listings have no return until the following month. Ordinary return rows have no delisting reason.</p></div></div>
    <Panel title="DATASET HEALTH" tag="ALL SOURCE ROWS"><div className="health-grid">{datasets.map(item=>{const d=meta.datasets.find(d=>d.id===item.id)||{};const missing=item.missing||item.missingValues||{};const cells=Object.values(missing).reduce((a,b)=>a+(typeof b==='number'?b:0),0);return <div className="health-card" key={item.id}><div><strong>{d.name||item.name||item.id}</strong><span className={(item.duplicates||item.duplicateKeys||0)>0?'negative':'positive'}>{(item.duplicates||item.duplicateKeys||0)>0?'CHECK KEYS':'UNIQUE KEYS'}</span></div><p>{n(item.rowCount??d.rowCount)} rows <span>·</span> {n(cells)} blank cells</p><div className="missing-fields">{Object.entries(missing).filter(([,v])=>v>0).map(([field,count])=><div key={field}><span>{field}</span><b>{n(count)}</b></div>)}{cells===0&&<span className="muted">No blank fields in recorded observations</span>}</div></div>;})}</div></Panel>
    <div className="info-grid"><div><span className="eyebrow">ACCOUNTING PUBLICATION DELAY</span><p>{data.reportLag?`${data.reportLag.min}–${data.reportLag.max} days; median ${data.reportLag.median} days.`:'Fundamentals become available on report_date, not fiscal_period_end.'} The historical cutoff always follows the publication date.</p></div><div><span className="eyebrow">DELISTING EVENTS</span><p>Failures, acquisitions, and other exits remain in the source. The final monthly return includes the delisting return.</p></div></div>
    {anomalies.length>0&&<Panel title="ACCOUNTING ANOMALY EXAMPLES" tag="INVESTIGATE, DO NOT AUTO-CORRECT"><DataTable columns={Object.keys(anomalies[0]).map(key=>meta.datasets.find(d=>d.id==='fundamentals').columns.find(c=>c.key===key)||({key,label:key,type:'string'}))} rows={anomalies} onRowClick={row=>onInspect({row,dataset:'fundamentals.csv · anomaly flag'})}/></Panel>}
    <Panel title="DATA CONVENTIONS"><div className="conventions-grid"><div><h3>Money is in $ millions</h3><p>Market cap, accounting figures, earnings forecasts, and ADV use $ millions. Returns and weights are decimal fractions displayed as percentages.</p></div><div><h3>Quarterly flows ≠ balance-sheet levels</h3><p>Earnings, sales, and operating cash flow cover one quarter. Book equity and total assets are levels. No annualization is applied to raw fields.</p></div><div><h3>No price candles are inferred</h3><p>The archive contains monthly total returns, with no open, high, low, close, or intraday observations. Index lines and monthly bars use only available data.</p></div><div><h3>Validation stays identifiable</h3><p>The proposed research window is 2001–2014; 2015–2020 is validation. This explorer displays data without computing signal ICs, fitting models, or running strategies.</p></div></div></Panel>
  </>;
}

export default function App() {
  const metaState=useData('/api/meta');
  const [view,setView]=useState('overview');const [company,setCompany]=useState('C0812');
  const [requestedDataset,setRequestedDataset]=useState('returns');const [command,setCommand]=useState('');const [commandMessage,setCommandMessage]=useState('');
  const [scope,setScope]=useState({start:'',asof:'2020-12-31',sector:'',benchmarkOnly:false});
  const [search,setSearch]=useState('');const debouncedSearch=useDebounced(search);
  const [selection,setSelection]=useState(null);const [sidebarOpen,setSidebarOpen]=useState(false);
  const companyState=useData(metaState.data?url('/api/companies',{asof:scope.asof,sector:scope.sector,benchmark_only:scope.benchmarkOnly,search:debouncedSearch}):null);
  const companies=companyState.data?.companies||[];
  function openCompany(id){setCompany(id);setView('company');setSidebarOpen(false);}
  async function runCommand(event){
    event?.preventDefault();const value=command.trim().toUpperCase();if(!value)return;
    const pages={...Object.fromEntries(VIEWS.map(([id],index)=>['F'+(index+1),id])),OV:'overview',MON:'overview',MONITOR:'overview',DES:'company',SECURITY:'company',COMP:'compare',COMPARE:'compare',DATA:'datasets',LIBRARY:'datasets',DQ:'quality',QUALITY:'quality'};
    if(pages[value]){setView(pages[value]);setCommand('');setCommandMessage('');return;}
    if(value==='HELP'){setCommandMessage('F1–F5 · MON · DES · COMP · DATA · DQ | C0812 FA / RET / EST / LIQ / WEB / MCAP / BW');return;}
    const match=value.match(/^(C[0-9]{4})(?:\s+(FA|RET|EST|LIQ|WEB|MCAP|BW|DES))?$/);
    if(!match){setCommandMessage('Unknown command. Type HELP for available commands.');return;}
    try{const response=await fetch(url('/api/company/'+match[1],{asof:scope.asof}));const result=await response.json();if(!response.ok)throw new Error(result.error);setRequestedDataset(({FA:'fundamentals',RET:'returns',EST:'estimates',LIQ:'liquidity',WEB:'alt_data',MCAP:'market_cap',BW:'benchmark',DES:'returns'})[match[2]]||'returns');openCompany(match[1]);setCommand('');setCommandMessage('');}catch(error){setCommandMessage(error.message||'Company unavailable at this date.');}
  }
  function setRange(years){if(!years){setScope(s=>({...s,start:''}));return;}const d=new Date(scope.asof+'T12:00:00Z');d.setUTCFullYear(d.getUTCFullYear()-years);d.setUTCDate(d.getUTCDate()+1);setScope(s=>({...s,start:d.toISOString().slice(0,10)}));}
  useEffect(()=>{const handler=e=>{if(/^F[1-5]$/.test(e.key)){e.preventDefault();setView(VIEWS[Number(e.key.slice(1))-1][0]);return;}const editing=['INPUT','SELECT','TEXTAREA'].includes(document.activeElement?.tagName);if(((e.metaKey||e.ctrlKey)&&e.key==='k')||(!editing&&e.key==='/')){e.preventDefault();document.getElementById('terminal-command')?.focus();}};document.addEventListener('keydown',handler);return()=>document.removeEventListener('keydown',handler);},[]);
  if(metaState.loading)return <div className="boot-screen"><div className="brand-icon">▥</div><h1>CS4973 <span>TERMINAL</span></h1><Loading text="Opening the research universe…"/><p>First launch indexes the supplied archive locally.</p></div>;
  if(metaState.error)return <div className="boot-screen"><h1>Local data service unavailable</h1><p>Start the project with <code>npm run dev</code> or <code>npm start</code>.</p><ErrorNotice state={metaState}/></div>;
  const meta=metaState.data;
  return <div className="app-shell">
    <header className="top-banner"><div className="brand"><span className="brand-icon">▥</span><strong>CS4973</strong><span className="brand-divider"/><span>RESEARCH TERMINAL</span></div><div className="top-status"><span className="status-dot"/> LOCAL DATA <span className="top-separator">/</span> <span>SIMULATED EQUITIES</span></div></header>
    <nav className="navigation" aria-label="Main views"><button className="mobile-toggle" onClick={()=>setSidebarOpen(!sidebarOpen)} aria-label="Toggle company list">☰</button>{VIEWS.map(([id,label],i)=><button key={id} className={view===id?'active':''} onClick={()=>setView(id)}><span className="nav-number">F{i+1}</span>{label}</button>)}<div className="nav-right">READ ONLY <span>↗</span></div></nav>
    <form className="command-bar" onSubmit={runCommand}><label htmlFor="terminal-command" className="command-label">COMMAND &gt;</label><input id="terminal-command" className="command-input" aria-label="Terminal command" value={command} onChange={e=>{setCommand(e.target.value);setCommandMessage('');}} placeholder="C0812 FA" autoComplete="off" spellCheck="false"/><button className="command-go" type="submit">GO ↵</button><span className={commandMessage?'command-error':'command-hint'}>{commandMessage||'MON  DES  COMP  DATA  DQ  |  / COMMAND'}</span></form>
    <div className="terminal-tape"><span className="tape-label">LATEST OBSERVATIONS</span>{[...companies].filter(c=>c.benchmark_weight>0).sort((a,b)=>(b.market_cap||0)-(a.market_cap||0)).slice(0,8).map(c=><button className="tape-item" key={c.company_id} title={c.last_return_date} onClick={()=>openCompany(c.company_id)}><span>{c.company_id}</span><b className={(c.ret||0)>=0?'positive':'negative'}>{c.ret>=0?'+':''}{pct(c.ret)}</b></button>)}</div>
    <div className="workspace"><aside className={`sidebar ${sidebarOpen?'open':''}`}><div className="sidebar-title"><span>UNIVERSE</span><span>{n(companyState.data?.total??companies.length)}</span></div><label className="search-field sidebar-search"><span>⌕</span><input id="company-search" aria-label="Search companies" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Company or sector"/></label><div className="sidebar-filters"><select aria-label="Filter sector" value={scope.sector} onChange={e=>setScope({...scope,sector:e.target.value})}><option value="">All sectors</option>{meta.sectors.map(s=><option key={typeof s==='string'?s:s.sector} value={typeof s==='string'?s:s.sector}>{typeof s==='string'?s:s.sector}</option>)}</select><label className="checkbox-label"><input type="checkbox" checked={scope.benchmarkOnly} onChange={e=>setScope({...scope,benchmarkOnly:e.target.checked})}/> Benchmark members only</label></div><div className="watchlist-heading"><span>COMPANY / SECTOR</span><span>LATEST RETURN</span></div><div className="company-list">{companyState.loading?<Loading text="Loading universe…"/>:companyState.error?<ErrorNotice state={companyState}/>:companies.length===0?<div className="empty">No companies match your filters.</div>:companies.map(c=><button key={c.company_id} className={`company-item ${company===c.company_id?'selected':''}`} title={`Last return: ${c.last_return_date||'not available'}`} onClick={()=>openCompany(c.company_id)}><span><strong>{c.company_id}{c.benchmark_weight>0&&<i title="Benchmark member"/>}</strong><small>{c.sector}</small></span><b className={(c.ret||0)>=0?'positive':'negative'}>{pct(c.ret)}</b></button>)}</div><div className="sidebar-bottom"><span className="status-dot"/> Source archive indexed locally<br/><small>Monthly observations · 11 sectors</small></div></aside>
    <div className="main-area"><div className="global-toolbar"><div className="date-controls"><label>FROM<input type="date" aria-label="Start date" value={scope.start} max={scope.asof} onInput={e=>setScope({...scope,start:e.currentTarget.value})} onChange={e=>setScope({...scope,start:e.target.value})}/></label><span className="date-arrow">→</span><label>AS OF<input type="date" aria-label="As of date" value={scope.asof} min="1996-02-01" max="2020-12-31" onInput={e=>{if(e.currentTarget.value)setScope({...scope,asof:e.currentTarget.value,start:scope.start>e.currentTarget.value?'':scope.start});}} onChange={e=>{if(e.target.value)setScope({...scope,asof:e.target.value,start:scope.start>e.target.value?'':scope.start});}}/></label></div><div className="quick-ranges">{[1,3,5].map(v=><button key={v} onClick={()=>setRange(v)}>{v}Y</button>)}<button className={!scope.start?'active':''} onClick={()=>setRange(0)}>ALL</button></div><div className="toolbar-note">{view==='quality'?'Quality audit covers the full archive':<>Published by <strong>{scope.asof}</strong></>}</div></div>
    <main className="main-content" key={view}>{view==='overview'&&<Overview meta={meta} scope={scope} companies={companies} onDataset={()=>setView('datasets')} onCompany={openCompany} onInspect={setSelection}/>} {view==='company'&&<CompanyView meta={meta} company={company} scope={scope} onInspect={setSelection} initialDataset={requestedDataset}/>} {view==='compare'&&<CompareView meta={meta} companies={companies} scope={scope} selected={company} onInspect={setSelection}/>} {view==='datasets'&&<DatasetView meta={meta} scope={scope} company={company} onInspect={setSelection} onCompany={openCompany}/>} {view==='quality'&&<QualityView meta={meta} onInspect={setSelection}/>}</main>
    <footer className="status-bar"><span><i className="status-dot"/> CONNECTED TO LOCAL ARCHIVE</span><span>{meta.datasets.length} DATASETS <b>·</b> {n(meta.totalRows)} ROWS <b>·</b> CS4973 / GROUP 1</span></footer></div></div>
    <SourceInspector selection={selection} onClose={()=>setSelection(null)} onCompany={openCompany}/>
  </div>;
}
