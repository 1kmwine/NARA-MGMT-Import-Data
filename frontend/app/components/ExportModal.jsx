'use client';

import { useState } from 'react';
import { Button } from './Button';

const SECTIONS = [
  { key: 'kpi', label: 'KPI 요약 (수입액·중량·단가·비중)' },
  { key: 'trend', label: '월별 수입 추이' },
  { key: 'ranking', label: '국가별 순위' },
  { key: 'composition', label: '세부 주종 비중' },
  { key: 'countryTable', label: '국가별 수입 표' },
];

export function ExportModal({ open, onClose, onExport, dbUrl, dbRange }) {
  const [selected, setSelected] = useState(() => Object.fromEntries(SECTIONS.map(s => [s.key, true])));
  const [format, setFormat] = useState('excel');
  // 직접 고른 값만 저장 — 강제 업데이트로 데이터 범위가 늘어도 기본값(전체 기간)은 자동으로 따라간다.
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const dbStart = start || dbRange.min;
  const dbEnd = end || dbRange.max;
  const [showDb, setShowDb] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dbError, setDbError] = useState('');

  if (!open) return null;

  const toggle = key => setSelected(cur => ({ ...cur, [key]: !cur[key] }));
  const anySelected = Object.values(selected).some(Boolean);

  // 파일 생성에 10초 안팎 걸릴 수 있어 '생성 중' 표시가 필요하고, 실패 사유(기간 오류 등)도 화면에 보여야 해서 fetch로 받는다.
  const downloadDb = async () => {
    setBusy(true);
    setDbError('');
    try {
      const res = await fetch(`${dbUrl}?start=${dbStart}&end=${dbEnd}`);
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || `다운로드 실패 (${res.status})`);
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement('a');
      a.href = url;
      a.download = `import_data_db_${dbStart.replace('-', '')}_${dbEnd.replace('-', '')}.xlsx`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch (e) {
      setDbError(e.message || '다운로드 실패');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      style={{ position: 'fixed', inset: 0, zIndex: 100, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(0,0,0,0.45)' }}
      onClick={onClose}
    >
      <div className="card elev-sm" style={{ width: 380, padding: 24 }} onClick={e => e.stopPropagation()}>
        <h3 style={{ margin: '0 0 4px' }}>내보내기</h3>
        <p className="text-muted" style={{ fontSize: 12, margin: '0 0 16px' }}>포함할 데이터를 선택하세요.</p>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 18 }}>
          {SECTIONS.map(s => (
            <label key={s.key} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
              <input type="checkbox" checked={!!selected[s.key]} onChange={() => toggle(s.key)} />
              {s.label}
            </label>
          ))}
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
            <input type="checkbox" checked={showDb} onChange={() => setShowDb(v => !v)} />
            DB 원본 (DB_RAW + HSCODE_INDEX)
          </label>
        </div>

        {showDb && (
          <div style={{ padding: 12, marginBottom: 18, borderRadius: 8, background: 'var(--color-surface)' }}>
            <div style={{ fontSize: 13, fontWeight: 600 }}>DB 원본 내려받기</div>
            <div className="text-muted" style={{ fontSize: 11, marginBottom: 10 }}>Excel · DB_RAW(선택 기간) + HSCODE_INDEX 시트</div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <input type="month" value={dbStart} min={dbRange.min} max={dbEnd} onChange={e => setStart(e.target.value)} style={{ fontSize: 12, padding: '4px 6px' }} />
              <span className="text-muted" style={{ fontSize: 12 }}>~</span>
              <input type="month" value={dbEnd} min={dbStart} max={dbRange.max} onChange={e => setEnd(e.target.value)} style={{ fontSize: 12, padding: '4px 6px' }} />
              <Button variant="secondary" size="sm" disabled={busy || !dbStart || !dbEnd || dbStart > dbEnd} onClick={downloadDb}>{busy ? '생성 중…' : '다운로드'}</Button>
            </div>
            {busy && <div className="text-muted" style={{ fontSize: 11, marginTop: 8 }}>파일을 만드는 중입니다. 전체 기간은 10~20초 걸릴 수 있어요.</div>}
            {dbError && <div style={{ fontSize: 11, marginTop: 8, color: 'var(--color-negative, #d4380d)' }}>{dbError}</div>}
          </div>
        )}

        <div className="seg" style={{ width: '100%', marginBottom: 20 }}>
          <button type="button" className="seg-opt" style={{ border: 'none', flex: 1, justifyContent: 'center', background: format === 'excel' ? 'var(--color-accent-soft)' : 'transparent', color: format === 'excel' ? 'var(--color-accent-hover)' : 'var(--color-text-primary)', fontWeight: format === 'excel' ? 600 : 400 }} onClick={() => setFormat('excel')}>Excel</button>
          <button type="button" className="seg-opt" style={{ border: 'none', flex: 1, justifyContent: 'center', background: format === 'pptx' ? 'var(--color-accent-soft)' : 'transparent', color: format === 'pptx' ? 'var(--color-accent-hover)' : 'var(--color-text-primary)', fontWeight: format === 'pptx' ? 600 : 400 }} onClick={() => setFormat('pptx')}>PPT</button>
        </div>

        <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
          <Button variant="ghost" size="sm" onClick={onClose}>취소</Button>
          <Button variant="secondary" size="sm" disabled={!anySelected} onClick={() => onExport(format, selected)}>내보내기</Button>
        </div>
      </div>
    </div>
  );
}
