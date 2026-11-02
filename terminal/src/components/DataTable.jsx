import React from 'react';
import { formatValue, normalizeUnit } from '../lib/format';
import './components.css';

function rowMatches(a, b) {
  if (!a || !b) return false;
  if (a === b) return true;
  const fields = ['company_id', 'date', 'report_date', 'fiscal_period_end', 'ipo_date'];
  const keys = fields.filter(key => key in a && key in b);
  return keys.length > 0 && keys.every(key => a[key] === b[key]);
}

export default function DataTable({ columns = [], rows = [], sort, direction = 'asc', onSort, onRowClick, selectedRow, compact = false }) {
  if (!columns.length) return <div className="cs-table-empty">No columns available.</div>;
  return (
    <div className={`cs-table-wrap${compact ? ' cs-table-compact' : ''}`} tabIndex={0} aria-label="Scrollable data table">
      <table className="cs-data-table">
        <thead><tr>{columns.map(column => (
          <th key={column.key} scope="col" aria-sort={sort === column.key ? (direction === 'asc' ? 'ascending' : 'descending') : undefined}
            className={column.type === 'number' || column.type === 'integer' ? 'cs-cell-number' : ''}>
            {onSort ? <button type="button" onClick={() => onSort(column.key)} title={`Sort by ${column.label || column.key}`}>
              <span>{column.label || column.key}</span>
              <span className={`cs-sort-arrow${sort === column.key ? ' cs-sort-active' : ''}`} aria-hidden="true">{sort === column.key ? (direction === 'asc' ? '↑' : '↓') : '↕'}</span>
            </button> : <span>{column.label || column.key}</span>}
            {column.unit && !['number', 'integer', 'count', 'text', 'date'].includes(column.unit) && <small>{column.unit === 'usd_m' ? 'USD millions' : ['percent', 'weight'].includes(normalizeUnit(column.unit)) ? '% (source: decimal)' : column.unit}</small>}
          </th>
        ))}</tr></thead>
        <tbody>{rows.length ? rows.map((row, index) => (
          <tr key={`${row.company_id || ''}:${row.date || row.report_date || row.ipo_date || ''}:${index}`} className={`${onRowClick ? 'cs-row-clickable ' : ''}${rowMatches(row, selectedRow) ? 'cs-row-selected' : ''}`}
            onClick={onRowClick ? () => onRowClick(row) : undefined}
            onKeyDown={onRowClick ? event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onRowClick(row); } } : undefined}
            tabIndex={onRowClick ? 0 : undefined} aria-label={onRowClick ? `Inspect row ${index + 1}` : undefined}>
            {columns.map(column => {
              const value = row[column.key];
              const isNumeric = typeof value === 'number' || column.type === 'number' || column.type === 'integer';
              const empty = value === null || value === undefined || value === '';
              return <td key={column.key} className={`${isNumeric ? 'cs-cell-number ' : ''}${empty ? 'cs-cell-missing' : ''}`}
                title={empty ? 'Missing / not supplied' : String(value)}>{empty ? '—' : formatValue(value, column.unit || (column.type === 'integer' ? 'integer' : 'number'))}</td>;
            })}
          </tr>
        )) : <tr><td colSpan={columns.length} className="cs-table-empty">No records match these filters.</td></tr>}</tbody>
      </table>
    </div>
  );
}
