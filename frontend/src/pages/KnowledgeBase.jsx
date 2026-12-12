
// frontend/src/pages/KnowledgeBase.jsx

import { useEffect, useMemo, useState } from "react";
import {
  getKbFiles,
  getKbSources,
  deleteKbSource,
} from "../api/backend";

export default function KnowledgeBase({
  onOpenDocument,
  selectedSources = [],
  onSelectedSourcesChange,
  refreshKey = 0,
}) {
  const [files, setFiles] = useState([]);
  const [sources, setSources] = useState([]);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState("");

  async function refreshAll() {
    try {
      const f = await getKbFiles();
      const src = await getKbSources();

      setFiles(f.files || []);
      setSources(src.sources || []);
    } catch (e) {
      setLog("Failed to load library information. Please check that the backend is running.");
    }
  }

  useEffect(() => {
    refreshAll();
  }, [refreshKey]);

  async function onDeleteSource(source) {
    if (!source) return;
    if (!window.confirm(`Remove "${source}" from the indexed library?`)) return;

    setBusy(true);
    setLog("");

    try {
      const res = await deleteKbSource(source);
      if (res.detail) {
        setLog(`Delete failed: ${res.detail}`);
      } else {
        setLog(`Removed source successfully. Deleted chunks: ${res.deleted_chunks ?? "?"}.`);
      }

      if (onSelectedSourcesChange) {
        onSelectedSourcesChange((selectedSources || []).filter((s) => s !== source));
      }

      await refreshAll();
    } catch (e) {
      setLog("Delete failed. Please check the backend.");
    } finally {
      setBusy(false);
    }
  }

  const [sortKey, setSortKey] = useState('name'); // options: number, name, type, indexed
  const [sortOrder, setSortOrder] = useState('asc'); // asc or desc

  const documents = useMemo(() => {
    // Prefer showing indexed sources when available — files may include unindexed uploads
    const base = sources.length ? sources : files;

    const list = [...base];

    function parseLeadingNumber(name) {
      const m = name.match(/^\s*(\d+)\b/);
      return m ? Number(m[1]) : null;
    }

    list.sort((a, b) => {
      // resolve presence in sources for indexed ordering
      const ia = sources.indexOf(a);
      const ib = sources.indexOf(b);

      let cmp = 0;

      if (sortKey === 'number') {
        const na = parseLeadingNumber(a) ?? Number.POSITIVE_INFINITY;
        const nb = parseLeadingNumber(b) ?? Number.POSITIVE_INFINITY;
        cmp = na - nb;
        if (cmp === 0) cmp = a.localeCompare(b);
      } else if (sortKey === 'type') {
        const ea = (a.split('.').pop() || '').toLowerCase();
        const eb = (b.split('.').pop() || '').toLowerCase();
        cmp = ea.localeCompare(eb) || a.localeCompare(b);
      } else if (sortKey === 'indexed') {
        // keep same semantics as before: items not in sources go to the end
        if (ia === -1 && ib === -1) cmp = a.localeCompare(b);
        else if (ia === -1) cmp = 1;
        else if (ib === -1) cmp = -1;
        else cmp = ia - ib;
      } else {
        // default: name
        cmp = a.localeCompare(b);
      }

      return sortOrder === 'asc' ? cmp : -cmp;
    });

    return list;
  }, [files, sources, sortKey, sortOrder]);

  function toggleSource(doc) {
    const current = selectedSources || [];
    const exists = current.includes(doc);

    const next = exists
      ? current.filter((s) => s !== doc)
      : [...current, doc];

    onSelectedSourcesChange?.(next);
  }

  function clearSelection() {
    onSelectedSourcesChange?.([]);
  }

  function selectAllDocuments() {
    onSelectedSourcesChange?.([...documents]);
  }

  return (
    <aside className="rm-library-sidebar">
      <div className="rm-library-header">
        <div>
          <div className="rm-library-title">Library</div>
          <div className="rm-library-subtitle">
            Your private research collection and active source scope.
          </div>
        </div>

        <div className="rm-library-header-actions">
          <button
            className="rm-button rm-button-secondary rm-button-small"
            onClick={refreshAll}
            disabled={busy}
          >
            Refresh
          </button>
        </div>
      </div>

      <div className="rm-library-section rm-library-section-fill">
        <div className="rm-library-section-title">
          <span>Documents</span>
          <span className="rm-library-count">{documents.length}</span>
        </div>

        <div className="rm-library-selection-bar">
          <div className="rm-library-selection-text">
            {/* Selected Scope box (keeps the SELECTED SCOPE ::before label via CSS) */}
            {/* Optionally show nothing or a brief note inside the box; summary moved below. */}
            {selectedSources.length === 0 ? "All documents selected" : null}
          </div>

          <div className="rm-library-selection-actions">
            <label className="rm-selection-field">
              <span className="rm-selection-label">Sort:</span>
              <select className="rm-select" value={sortKey} onChange={(e) => setSortKey(e.target.value)}>
                <option value="name">Name</option>
                <option value="number">Leading number</option>
                <option value="type">File type</option>
                <option value="indexed">Indexed order</option>
              </select>
            </label>

            <label className="rm-selection-field">
              <span className="rm-selection-label">Order:</span>
              <select className="rm-select" value={sortOrder} onChange={(e) => setSortOrder(e.target.value)}>
                <option value="asc">Ascending</option>
                <option value="desc">Descending</option>
              </select>
            </label>

            <div className="rm-library-actions-inline">
              <button
                type="button"
                className="rm-library-mini-action"
                onClick={selectAllDocuments}
                disabled={documents.length === 0}
              >
                Select all
              </button>
              <button
                type="button"
                className="rm-library-mini-action"
                onClick={clearSelection}
                disabled={selectedSources.length === 0}
              >
                Clear
              </button>
            </div>
          </div>
        </div>

        {/* Summary moved after the Selected Scope box as requested */}
        <div className="rm-library-selection-summary">
          {selectedSources.length === 0
            ? "Using all documents"
            : `Using ${selectedSources.length} selected document${selectedSources.length > 1 ? "s" : ""}`}
        </div>

        {documents.length === 0 ? (
          <div className="rm-empty-state">No documents found.</div>
        ) : (
          <div className="rm-library-list">
            {documents.map((doc) => {
              const checked = selectedSources.includes(doc);

              return (
                <div key={doc} className="rm-library-item">
                  <label className="rm-library-check">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleSource(doc)}
                    />
                  </label>

                  <div className="rm-library-item-main">
                    <button
                      type="button"
                      className="rm-library-doc-name"
                      onClick={() => onOpenDocument?.(doc)}
                      title={doc}
                    >
                      {doc}
                    </button>

                    <div className="rm-library-item-meta">
                      <span className={`rm-library-status-chip ${checked ? "selected" : ""}`}>
                        {checked ? "Selected" : "Indexed"}
                      </span>
                    </div>
                  </div>

                  <button
                    className="rm-library-delete"
                    onClick={() => onDeleteSource(doc)}
                    disabled={busy}
                    title="Remove document"
                  >
                    Delete
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {log && <div className="rm-log-banner">{log}</div>}
    </aside>
  );
}

