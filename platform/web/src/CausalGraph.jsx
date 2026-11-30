import React from 'react';

// Stable phase columns make the backend's time ordering visible.
export function CausalGraph({graph, selected, onSelect, label}) {
  const phases = [...new Set(graph.nodes.map(n => n.phase))].sort((a,b) => a-b);
  const columns = phases.map(phase => graph.nodes.filter(n => n.phase === phase).sort((a,b) => a.id.localeCompare(b.id)));
  const width = Math.max(720, phases.length * 190);
  const height = Math.max(260, ...columns.map(nodes => nodes.length * 64 + 40));
  const positions = Object.fromEntries(columns.flatMap((nodes,col) => nodes.map((node,row) => [node.id,{x:col*190+95,y:row*64+36}])));
  return <div className="causal-canvas"><svg viewBox={`0 0 ${width} ${height}`} style={{minWidth:width}} role="group" aria-label={label}>
    <defs><marker id="causal-arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L0,6 L6,3 z" fill="var(--mut)"/></marker></defs>
    {graph.edges.map(edge => {const a=positions[edge.source],b=positions[edge.target];return <path key={`${edge.source}:${edge.target}:${edge.lag}`} d={`M${a.x+76},${a.y} C${a.x+110},${a.y} ${b.x-110},${b.y} ${b.x-76},${b.y}`} fill="none" stroke={edge.source===selected||edge.target===selected?'var(--teal)':'var(--line)'} strokeDasharray={edge.lag?'5 3':undefined} markerEnd="url(#causal-arrow)"/>;})}
    {graph.nodes.map(node => {const p=positions[node.id];return <g key={node.id} role="button" tabIndex="0" aria-label={node.id} aria-pressed={selected===node.id} onClick={() => onSelect(node.id)} onKeyDown={e => {if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(node.id);}}} style={{cursor:'pointer'}}><rect x={p.x-76} y={p.y-20} width="152" height="40" rx="10" fill={selected===node.id?'var(--tint)':'var(--card)'} stroke={selected===node.id?'var(--teal)':'var(--line)'}/><text x={p.x} y={p.y+4} textAnchor="middle" fontSize="10" fill="var(--ink)">{node.id}</text><title>{node.group} · {node.unit ?? '—'} · {node.access}</title></g>;})}
  </svg></div>;
}
