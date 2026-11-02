import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { formatDate, formatNumber, formatValue, normalizeUnit, unitLabel } from '../lib/format';
import './components.css';

const COLORS = ['#ffad45', '#4dd4e8', '#b79aff', '#64d7a0', '#f081a6', '#e6d274'];
const DAY = 86400000;
const isValue = value => value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value));
const timestamp = date => new Date(`${String(date).slice(0, 10)}T00:00:00Z`).getTime();

export function lineSegments(points, x, y) {
  const segments = [];
  let segment = [];
  points.forEach(point => {
    if (isValue(point.value)) segment.push(`${x(point.time).toFixed(2)},${y(Number(point.value)).toFixed(2)}`);
    else if (segment.length) { segments.push(segment); segment = []; }
  });
  if (segment.length) segments.push(segment);
  return segments;
}

export function nearestPointAtTime(series, time, targetValue = null) {
  let nearest = null;
  let distance = Infinity;
  for (const item of series) {
    const point = item.points.find(candidate => candidate.time === time && isValue(candidate.value));
    if (!point) continue;
    // Without a pointer position, keyboard inspection follows legend order.
    if (targetValue === null) return { point, series: item };
    const nextDistance = Math.abs(Number(point.value) - targetValue);
    if (nextDistance < distance) { nearest = { point, series: item }; distance = nextDistance; }
  }
  return nearest;
}

function axisValue(value, unit) {
  if (normalizeUnit(unit) === 'percent' || normalizeUnit(unit) === 'weight') return `${formatNumber(value * 100, { maximumFractionDigits: Math.abs(value) < 0.01 ? 2 : 1 })}%`;
  return formatNumber(value, { notation: Math.abs(value) >= 10000 ? 'compact' : 'standard', maximumFractionDigits: Math.abs(value) < 1 ? 3 : 1 });
}

export default function Chart({ series = [], unit = 'number', kind = 'line', height = 300, onPointSelect, title = 'Historical data' }) {
  const frameRef = useRef(null);
  const svgRef = useRef(null);
  const dragRef = useRef(null);
  const [size, setSize] = useState({ width: 900, height });
  const [hover, setHover] = useState(null);
  const [dragTo, setDragTo] = useState(null);
  const [zoom, setZoom] = useState(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [hidden, setHidden] = useState(new Set());
  const clipId = useId().replaceAll(':', '');

  const prepared = useMemo(() => series.map((item, index) => ({ ...item, color: item.color || COLORS[index % COLORS.length], points: (item.points || []).map(point => ({ ...point, time: timestamp(point.date) })).filter(point => Number.isFinite(point.time)).sort((a, b) => a.time - b.time) })), [series]);
  const identity = prepared.map(item => `${item.id}:${item.points.map(point => `${point.date}=${point.value ?? 'null'}`).join(',')}`).join('|');
  useEffect(() => { setZoom(null); setHover(null); setHidden(new Set()); }, [identity, unit, title]);
  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) return undefined;
    const observer = new ResizeObserver(entries => {
      const bounds = entries[0].contentRect;
      setSize({ width: Math.max(280, bounds.width), height: Math.max(180, bounds.height) });
    });
    observer.observe(frame);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (!fullscreen) return undefined;
    const listener = event => { if (event.key === 'Escape') setFullscreen(false); };
    document.addEventListener('keydown', listener);
    return () => document.removeEventListener('keydown', listener);
  }, [fullscreen]);

  const visible = prepared.filter(item => !hidden.has(item.id));
  const allDates = [...new Set(visible.flatMap(item => item.points.map(point => point.time)))].sort((a, b) => a - b);
  const dates = zoom ? allDates.filter(time => time >= zoom[0] && time <= zoom[1]) : allDates;
  const shown = visible.map(item => ({ ...item, points: zoom ? item.points.filter(point => point.time >= zoom[0] && point.time <= zoom[1]) : item.points }));
  const values = shown.flatMap(item => item.points.filter(point => isValue(point.value)).map(point => Number(point.value)));
  const hasData = values.length > 0;
  const W = size.width, H = size.height;
  const margin = { top: 28, right: 22, bottom: 34, left: W < 500 ? 54 : 68 };
  const plotW = W - margin.left - margin.right, plotH = H - margin.top - margin.bottom;
  const first = dates[0] || 0, last = dates.at(-1) || first + DAY;
  const domainX = last - first || DAY * 30;
  const barInset = kind === 'bar' && dates.length > 1 ? plotW / dates.length / 2 : 0;
  let min = hasData ? Math.min(...values) : 0, max = hasData ? Math.max(...values) : 1;
  if (kind === 'bar') { min = Math.min(min, 0); max = Math.max(max, 0); }
  const padding = (max - min || Math.abs(max) || 1) * 0.09;
  min -= padding; max += padding;
  const x = time => margin.left + (dates.length === 1 ? plotW / 2 : barInset + (time - first) / domainX * (plotW - 2 * barInset));
  const y = value => margin.top + (max - value) / (max - min) * plotH;
  const yTicks = Array.from({ length: 5 }, (_, index) => min + (max - min) * index / 4);
  const tickCount = Math.min(dates.length, W < 500 ? 3 : 6);
  const xTicks = [...new Set(Array.from({ length: tickCount }, (_, index) => dates[Math.round(index * (dates.length - 1) / Math.max(1, tickCount - 1))]))];
  const hoverTime = hover !== null ? dates[Math.max(0, Math.min(dates.length - 1, hover))] : null;
  const inspected = shown.map(item => ({ series: item, point: item.points.find(point => point.time === hoverTime) })).filter(item => item.point);

  function indexAt(event) {
    const bounds = svgRef.current.getBoundingClientRect();
    const mouseX = (event.clientX - bounds.left) * W / bounds.width;
    const time = first + Math.max(0, Math.min(1, (mouseX - margin.left - barInset) / (plotW - 2 * barInset))) * domainX;
    let closest = 0;
    for (let index = 1; index < dates.length; index += 1) if (Math.abs(dates[index] - time) < Math.abs(dates[closest] - time)) closest = index;
    return closest;
  }
  function selectAt(index, targetValue = null) {
    const selection = nearestPointAtTime(shown, dates[index], targetValue);
    if (selection) onPointSelect?.(selection.point, selection.series);
  }
  function pointerUp(event) {
    if (dragRef.current === null) return;
    const end = indexAt(event), start = dragRef.current;
    if (Math.abs(end - start) >= 2) setZoom([dates[Math.min(start, end)], dates[Math.max(start, end)]]);
    else {
      const bounds = svgRef.current.getBoundingClientRect();
      const pointerY = (event.clientY - bounds.top) * H / bounds.height;
      const targetValue = max - (pointerY - margin.top) / plotH * (max - min);
      selectAt(end, targetValue);
    }
    dragRef.current = null; setDragTo(null);
    if (svgRef.current?.hasPointerCapture(event.pointerId)) svgRef.current.releasePointerCapture(event.pointerId);
  }
  function keyboard(event) {
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      event.preventDefault();
      setHover(index => Math.max(0, Math.min(dates.length - 1, (index ?? (event.key === 'ArrowLeft' ? dates.length : -1)) + (event.key === 'ArrowRight' ? 1 : -1))));
    } else if (event.key === 'Enter' && hover !== null) selectAt(hover);
    else if (event.key === 'Home') { event.preventDefault(); setHover(0); }
    else if (event.key === 'End') { event.preventDefault(); setHover(dates.length - 1); }
    else if (event.key === 'Escape') { setHover(null); setZoom(null); }
  }

  return (
    <section className={`cs-chart${fullscreen ? ' cs-chart-fullscreen' : ''}`} aria-label={title}>
      <div className="cs-chart-toolbar">
        <span className="cs-chart-unit">{unitLabel(unit)}</span>
        <div className="cs-chart-tools">
          {zoom && <button type="button" onClick={() => { setZoom(null); setHover(null); }}>Reset zoom</button>}
          <span className="cs-chart-hint">Drag to zoom · click to inspect</span>
          <button type="button" className="cs-chart-expand" onClick={() => setFullscreen(value => !value)} title={fullscreen ? 'Exit fullscreen' : 'Expand chart'} aria-label={fullscreen ? 'Exit fullscreen chart' : 'Expand chart'}>{fullscreen ? '↙' : '⛶'}</button>
        </div>
      </div>
      <div ref={frameRef} className="cs-chart-frame" style={{ height: fullscreen ? 'calc(100vh - 172px)' : height }}>
        {!hasData && <div className="cs-chart-empty"><span>∿</span><strong>{hidden.size === prepared.length && prepared.length ? 'All series hidden' : 'No observations in this selection'}</strong><p>{hidden.size === prepared.length && prepared.length ? 'Select a legend item to show its series.' : 'Try another metric, company, or date range.'}</p></div>}
        <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}. ${dates.length} dates. Use arrow keys to inspect observations, Enter to select, or drag to zoom.`} tabIndex={hasData ? 0 : -1}
          onKeyDown={keyboard}
          onPointerMove={event => { if (!hasData) return; const index = indexAt(event); setHover(index); if (dragRef.current !== null) setDragTo(index); }}
          onPointerLeave={() => { if (dragRef.current === null) setHover(null); }}
          onPointerDown={event => { if (!hasData || event.button !== 0) return; const index = indexAt(event); dragRef.current = index; setDragTo(index); svgRef.current.setPointerCapture(event.pointerId); }}
          onPointerUp={pointerUp}
          onPointerCancel={() => { dragRef.current = null; setDragTo(null); }}>
          <title>{title}</title>
          <defs><clipPath id={clipId}><rect x={margin.left - 1} y={margin.top - 1} width={plotW + 2} height={plotH + 2} /></clipPath></defs>
          {hasData && <>
            {yTicks.map((tick, index) => <g key={index}><line className="cs-chart-grid" x1={margin.left} x2={W - margin.right} y1={y(tick)} y2={y(tick)} /><text className="cs-chart-axis" x={margin.left - 12} y={y(tick) + 4} textAnchor="end">{axisValue(tick, unit)}</text></g>)}
            {xTicks.map((time, index) => <g key={time}><line className="cs-chart-grid cs-chart-grid-vertical" x1={x(time)} x2={x(time)} y1={margin.top} y2={H - margin.bottom} /><text className="cs-chart-axis" x={x(time)} y={H - 10} textAnchor={index === 0 ? 'start' : index === xTicks.length - 1 ? 'end' : 'middle'}>{formatDate(new Date(time).toISOString(), true)}</text></g>)}
            {min < 0 && max > 0 && <line className="cs-chart-zero" x1={margin.left} x2={W - margin.right} y1={y(0)} y2={y(0)} />}
            <g clipPath={`url(#${clipId})`}>
              {shown.map((item, seriesIndex) => kind === 'bar' ? item.points.filter(point => isValue(point.value)).map((point, index) => {
                const barWidth = Math.min(26, plotW / Math.max(1, dates.length) * 0.75 / shown.length);
                const left = x(point.time) - barWidth * shown.length / 2 + barWidth * seriesIndex;
                const zero = y(0), pointY = y(Number(point.value));
                return <rect key={`${item.id}:${index}`} x={left} y={Math.min(pointY, zero)} width={Math.max(1, barWidth - 0.6)} height={Math.max(1, Math.abs(zero - pointY))} fill={shown.length === 1 ? (point.value < 0 ? '#ff4040' : '#00ff66') : item.color} opacity={hoverTime === point.time ? 1 : 0.9} />;
              }) : <g key={item.id}>{lineSegments(item.points, x, y).map((segment, index) => segment.length === 1 ? <circle key={index} cx={Number(segment[0].split(',')[0])} cy={Number(segment[0].split(',')[1])} r={3} fill={item.color} /> : <polyline key={index} points={segment.join(' ')} fill="none" stroke={item.color} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" />)}</g>)}
              {dragRef.current !== null && dragTo !== null && <rect x={Math.min(x(dates[dragRef.current]), x(dates[dragTo]))} y={margin.top} width={Math.abs(x(dates[dragTo]) - x(dates[dragRef.current]))} height={plotH} fill="#ffad45" opacity="0.12" stroke="#ffad45" />}
              {hoverTime !== null && <g><line x1={x(hoverTime)} x2={x(hoverTime)} y1={margin.top} y2={H - margin.bottom} stroke="#8495a7" strokeDasharray="3 4" />{inspected.filter(item => isValue(item.point.value)).map(item => <circle key={item.series.id} cx={x(hoverTime)} cy={y(Number(item.point.value))} r={4} fill={item.series.color} stroke="#080d13" strokeWidth={2} />)}</g>}
            </g>
          </>}
        </svg>
        {hasData && hoverTime !== null && inspected.length > 0 && <div className="cs-chart-tooltip" style={{ left: x(hoverTime) > W * 0.58 ? undefined : Math.min(W - 205, x(hoverTime) + 15), right: x(hoverTime) > W * 0.58 ? Math.max(8, W - x(hoverTime) + 15) : undefined }}>
          <strong>{formatDate(new Date(hoverTime).toISOString())}</strong>
          {inspected.map(({ series: item, point }) => <div className="cs-tooltip-row" key={item.id}><span><i style={{ background: item.color }} />{item.name || item.id}</span><b>{formatValue(point.value, unit)}</b></div>)}
          {inspected[0]?.point?.source?.fiscal_period_end && <small>Fiscal period: {inspected[0].point.source.fiscal_period_end}<br />Published: {inspected[0].point.source.report_date}</small>}
          {onPointSelect && <small>Click / Enter to inspect source</small>}
        </div>}
      </div>
      {prepared.length > 0 && <div className="cs-chart-legend">{prepared.map(item => {
        const point = hoverTime !== null ? item.points.find(point => point.time === hoverTime) : (zoom ? item.points.filter(point => point.time >= zoom[0] && point.time <= zoom[1]) : item.points).filter(point => isValue(point.value)).at(-1);
        return <button type="button" key={item.id} aria-pressed={!hidden.has(item.id)} className={hidden.has(item.id) ? 'cs-legend-hidden' : ''} onClick={() => setHidden(previous => { const next = new Set(previous); next.has(item.id) ? next.delete(item.id) : next.add(item.id); setHover(null); return next; })} title={`Show or hide ${item.name || item.id}`}>
          <i style={{ background: item.color }} /><span>{item.name || item.id}</span><b>{formatValue(point?.value, unit)}</b>
        </button>;
      })}<span className="cs-chart-observations">{dates.length.toLocaleString()} dates{zoom ? ' · zoomed' : ''}</span></div>}
    </section>
  );
}
