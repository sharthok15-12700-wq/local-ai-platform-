import { useEffect, useMemo, useState } from "react";

const DEFAULT_BACKEND = "http://127.0.0.1:8000";
const BACKEND_URL = import.meta?.env?.VITE_BACKEND_URL || DEFAULT_BACKEND;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function getPaperMapDelayMs(mode) {
  return mode === "detailed" ? 4200 : 2800;
}

export default function GraphView({ refreshKey = 0 }) {
  const [sources, setSources] = useState([]);
  const [selectedSource, setSelectedSource] = useState("");
  const [loadingSources, setLoadingSources] = useState(false);
  const [loadingMap, setLoadingMap] = useState(false);
  const [error, setError] = useState("");
  const [paperMapPerDoc, setPaperMapPerDoc] = useState(null);
  const [expandedSections, setExpandedSections] = useState(new Set());

  const [generationMode, setGenerationMode] = useState("fast");

  async function loadSources({ keepSelection = true } = {}) {
    setLoadingSources(true);
    setError("");

    try {
      const res = await fetch(`${BACKEND_URL}/kb/sources`);
      if (!res.ok) throw new Error(`GET /kb/sources failed: ${res.status}`);

      const data = await res.json();
      const list = Array.isArray(data?.sources) ? data.sources : [];
      setSources(list);

      setSelectedSource((prev) => {
        if (keepSelection && prev && list.includes(prev)) {
          return prev;
        }
        return list[0] || "";
      });
    } catch (e) {
      setError(String(e?.message || e));
    } finally {
      setLoadingSources(false);
    }
  }

  useEffect(() => {
    loadSources({ keepSelection: true });
  }, [refreshKey]);

  useEffect(() => {
    loadSources({ keepSelection: true });
  }, []);

  function clearCurrentMap() {
    setPaperMapPerDoc(null);
    setExpandedSections(new Set());
  }

  function toggleSection(title) {
    setExpandedSections((prev) => {
      const next = new Set(prev);
      if (next.has(title)) next.delete(title);
      else next.add(title);
      return next;
    });
  }

  function getPayload() {
    if (generationMode === "detailed") {
      return {
        max_chunks_per_source: 80,
        max_chars_per_chunk: 950,
        max_chars_total_per_doc: 26000,
        bullets_per_section: 4,
        detail_mode: "detailed",
      };
    }

    return {
      max_chunks_per_source: 55,
      max_chars_per_chunk: 800,
      max_chars_total_per_doc: 18000,
      bullets_per_section: 3,
      detail_mode: "fast",
    };
  }

  async function generatePaperMap() {
    if (!selectedSource) {
      setError("Please select one document first.");
      return;
    }

    setLoadingMap(true);
    setError("");
    clearCurrentMap();

    try {
      const delayMs = getPaperMapDelayMs(generationMode);

      const [res] = await Promise.all([
        fetch(`${BACKEND_URL}/kb/mindmap`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            sources: [selectedSource],
            ...getPayload(),
          }),
        }),
        sleep(delayMs),
      ]);

      if (!res.ok) {
        const t = await res.text();
        throw new Error(`POST /kb/mindmap failed: ${res.status}\n${t}`);
      }

      const data = await res.json();
      const perDoc = data?.per_doc || {};
      setPaperMapPerDoc(perDoc);

      const sections = perDoc?.[selectedSource]?.sections || [];
      setExpandedSections(new Set(sections.map((s) => s.title)));
    } catch (e) {
      setError(String(e?.message || e));
    } finally {
      setLoadingMap(false);
    }
  }

  const activeSections = useMemo(() => {
    if (!paperMapPerDoc || !selectedSource) return [];
    return paperMapPerDoc?.[selectedSource]?.sections || [];
  }, [paperMapPerDoc, selectedSource]);

  const activeMeta = useMemo(() => {
    if (!paperMapPerDoc || !selectedSource) return null;
    return paperMapPerDoc?.[selectedSource]?.meta || null;
  }, [paperMapPerDoc, selectedSource]);

  return (
    <section className="rm-page">
      <div className="rm-page-hero">
        <div>
          <h1>Paper Map</h1>
          <p>
            Explore the structured summary for the selected paper.
          </p>
        </div>

        <div className="rm-page-actions">
          <button
            className="rm-button rm-button-secondary"
            onClick={() => loadSources({ keepSelection: true })}
            disabled={loadingSources}
          >
            {loadingSources ? "Refreshing..." : "Refresh documents"}
          </button>

          <button
            className="rm-button rm-button-primary"
            onClick={generatePaperMap}
            disabled={loadingMap || !selectedSource}
          >
            {loadingMap ? "Creating paper map..." : "Create paper map"}
          </button>
        </div>
      </div>

      <div className="rm-atlas-layout">
        <aside className="rm-card rm-atlas-sidebar">
          <div className="rm-card-title">Select a document</div>
          

          {loadingSources ? (
            <div className="rm-muted">Loading indexed documents...</div>
          ) : (
            <>
              <div className="rm-inline-actions">
                <button
                  className="rm-button rm-button-secondary"
                  onClick={() => {
                    if (!sources.length) return;
                    setSelectedSource(sources[0]);
                    clearCurrentMap();
                  }}
                >
                  Select first document
                </button>

                <button
                  className="rm-button rm-button-secondary"
                  onClick={() => {
                    setSelectedSource("");
                    clearCurrentMap();
                  }}
                >
                  Clear selection
                </button>
              </div>

              <div className="rm-source-list">
                {sources.length === 0 ? (
                  <div className="rm-empty-state">
                    No indexed documents were found. Please upload or index a paper first.
                  </div>
                ) : (
                  sources.map((s) => (
                    <label key={s} className="rm-source-checkbox">
                      <input
                        type="radio"
                        name="paper-map-source"
                        checked={selectedSource === s}
                        onChange={() => {
                          setSelectedSource(s);
                          clearCurrentMap();
                        }}
                      />
                      <span>{s}</span>
                    </label>
                  ))
                )}
              </div>

            </>
          )}

          <div className="rm-sidebar-section">
            <div className="rm-card-title">Generation style</div>
            <div className="rm-card-subtitle">
              Choose a faster or slightly more detailed paper map 
            </div>

            <div className="rm-field">
              <label>Generation mode</label>
              <select
                value={generationMode}
                onChange={(e) => setGenerationMode(e.target.value)}
              >
                <option value="fast">Faster</option>
                <option value="detailed">More detailed</option>
              </select>
            </div>

            
          </div>

          {activeMeta && (
            <div className="rm-sidebar-section">
              <div className="rm-card-title">Current document status</div>

              <div className="rm-inline-note">
                <strong>{selectedSource}</strong>
              </div>

              <div className="rm-stat-grid" style={{ marginTop: 12 }}>
                <div className="rm-stat-item">
                  <span className="rm-stat-label">Sections used: </span>
                  <span className="rm-stat-value">{activeMeta.sections_used}</span>
                </div>
                <div className="rm-stat-item">
                  
                  
                </div>
              </div>
            </div>
          )}

          {error && <div className="rm-log-banner rm-log-error">{error}</div>}
        </aside>

        <div className="rm-card rm-atlas-main">
          <div className="rm-atlas-header">
            
          </div>

          <div className="rm-atlas-canvas">
            {loadingMap ? (
              <div className="rm-paper-map-loading">
                <div className="rm-paper-map-spinner" />
                <div className="rm-paper-map-loading-title">Creating paper map...</div>
                <div className="rm-paper-map-loading-text">
                  Reading the selected document and preparing a clear section-based summary.
                </div>
              </div>
            ) : !activeSections.length ? (
              <div className="rm-empty-state">
                Select one document and click <strong>Create paper map</strong> to generate the structured paper view.
              </div>
            ) : (
              <div className="rm-paper-map">
                <div className="rm-paper-map-root">{selectedSource}</div>

                {activeSections.map((section) => {
                  const isOpen = expandedSections.has(section.title);

                  return (
                    <div key={section.title} className="rm-paper-map-section">
                      <button
                        className="rm-paper-map-section-title"
                        onClick={() => toggleSection(section.title)}
                      >
                        <span>{isOpen ? "▼" : "▶"}</span>
                        <span>{section.title}</span>
                      </button>

                      {isOpen && (
                        <ul className="rm-paper-map-bullets">
                          {section.bullets.map((bullet, idx) => (
                            <li key={`${section.title}-${idx}`} className="rm-paper-map-bullet">
                              {bullet}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {activeMeta && !loadingMap && (
            <div className="rm-atlas-footer">
              Sections: <strong>{activeMeta.sections_used}</strong>
              
              
            </div>
          )}
        </div>
      </div>
    </section>
  );
}