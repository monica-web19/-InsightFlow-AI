import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  BookOpen,
  Bot,
  CheckCircle2,
  FileText,
  Search,
  Sparkles,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { useProject } from '../context/ProjectContext';
import { analystService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

const STARTER_QUESTIONS = [
  'Summarize this document.',
  'Explain the key requirements or terms.',
  'Compare information across the uploaded documents.',
  'What risks, penalties, or deadlines are mentioned?',
];

export function DocumentsPage() {
  const [searchParams] = useSearchParams();
  const { projects, activeProjectId, selectProject } = useProject();
  const urlProjectId = searchParams.get('projectId');
  const effectiveProjectId = urlProjectId ? Number(urlProjectId) : activeProjectId;

  const [docs, setDocs] = useState([]);
  const [ragConfig, setRagConfig] = useState(null);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [mode, setMode] = useState('ask'); // 'ask' | 'search'
  const [query, setQuery] = useState('');
  const [qaResult, setQaResult] = useState(null);
  const [searchHits, setSearchHits] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef(null);

  useEffect(() => {
    if (urlProjectId && Number(urlProjectId) !== activeProjectId) {
      selectProject(Number(urlProjectId));
    }
  }, [urlProjectId, activeProjectId, selectProject]);

  const loadDocs = useCallback(async () => {
    if (!effectiveProjectId) return;
    try {
      const res = await analystService.listDocuments(effectiveProjectId);
      setDocs(res?.documents || []);
      setRagConfig(res?.configuration || null);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [effectiveProjectId]);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const toggleDocSelection = (id) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleUpload = async (file) => {
    if (!file || !effectiveProjectId) return;
    setUploading(true);
    setUploadStatus(`Uploading & indexing "${file.name}" into ChromaDB + BM25...`);
    setError('');
    try {
      const uploaded = await analystService.uploadDocument({ projectId: effectiveProjectId, file });
      setUploadStatus(
        `Indexed "${uploaded.name}" (${uploaded.page_count} pages, ${uploaded.chunk_count} chunks).`
      );
      await loadDocs();
    } catch (err) {
      setUploadStatus('');
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const handleSubmit = async (e, overrideText = null) => {
    if (e) e.preventDefault();
    const text = (overrideText ?? query).trim();
    if (!text || !effectiveProjectId) return;
    setBusy(true);
    setError('');
    try {
      const docFilter = selectedDocIds.length > 0 ? selectedDocIds : null;
      if (mode === 'ask') {
        const res = await analystService.askDocuments({
          project_id: effectiveProjectId,
          question: text,
          top_k: 6,
          document_ids: docFilter,
        });
        setQaResult(res);
      } else {
        const res = await analystService.searchDocuments({
          project_id: effectiveProjectId,
          query: text,
          top_k: 8,
          document_ids: docFilter,
        });
        setSearchHits(res.results || []);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await analystService.deleteDocument(id);
      setSelectedDocIds((prev) => prev.filter((x) => x !== id));
      await loadDocs();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <DashboardLayout
      title="Document Intelligence (Hybrid RAG)"
      subtitle="Upload PDFs, index with Hugging Face embeddings in ChromaDB + BM25, and ask grounded questions"
    >
      <div className="space-y-6">
        {/* Top Project & Engine Bar */}
        <div className="glass-card p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span className="inline-flex items-center gap-1.5 font-semibold text-plum-500">
              <Sparkles className="h-4 w-4" />
              Hybrid RAG Engine
            </span>
            {ragConfig && (
              <span className="rounded-full bg-slate-100 dark:bg-plum-900 px-3 py-1 text-[11px] text-slate-500">
                {ragConfig.vector_store} + {ragConfig.keyword_engine} ({ragConfig.fusion})
              </span>
            )}
          </div>
          <select
            value={effectiveProjectId || ''}
            onChange={(e) => {
              selectProject(Number(e.target.value));
              setSelectedDocIds([]);
              setQaResult(null);
              setSearchHits([]);
            }}
            className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3.5 py-2 text-xs font-medium min-w-[240px]"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-xs text-status-error flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        {uploadStatus && (
          <div className="rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-xs text-status-success dark:text-status-success flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{uploadStatus}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left: Upload & Project PDFs */}
          <div className="lg:col-span-4 glass-card p-6 space-y-4">
            <h3 className="font-display text-base font-bold">Project Documents</h3>
            <div
              onClick={() => !uploading && fileRef.current?.click()}
              className="cursor-pointer rounded-2xl border-2 border-dashed border-slate-300 dark:border-white/15 p-6 text-center hover:border-plum-500/50"
            >
              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.docx,.txt,.md"
                className="hidden"
                onChange={(e) => handleUpload(e.target.files?.[0])}
              />
              <UploadCloud className="h-8 w-8 text-plum-500 mx-auto mb-2" />
              <p className="text-xs font-semibold">
                {uploading ? 'Extracting & Embedding PDF...' : 'Upload PDF (or DOCX, TXT, MD)'}
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                Isolated per user & project in ChromaDB
              </p>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-500">
                  Indexed Files ({docs.length})
                </span>
                {selectedDocIds.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setSelectedDocIds([])}
                    className="text-[11px] text-plum-500 hover:underline"
                  >
                    Clear filter ({selectedDocIds.length})
                  </button>
                )}
              </div>

              {docs.length === 0 ? (
                <p className="text-xs text-slate-400">No documents uploaded to this project yet.</p>
              ) : (
                docs.map((d) => {
                  const checked = selectedDocIds.includes(d.id);
                  return (
                    <div
                      key={d.id}
                      onClick={() => toggleDocSelection(d.id)}
                      className={`cursor-pointer rounded-xl border p-3 flex items-center justify-between gap-2 text-xs transition-colors ${
                        checked
                          ? 'border-plum-500 bg-plum-500/10'
                          : 'border-slate-200/80 dark:border-white/10 hover:border-plum-500/40'
                      }`}
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => {}}
                          className="rounded text-plum-500 shrink-0"
                        />
                        <FileText className="h-4 w-4 text-champagne-500 shrink-0" />
                        <div className="min-w-0">
                          <p className="truncate font-semibold">{d.name}</p>
                          <p className="text-[11px] text-slate-400">
                            {d.file_type} • {d.page_count}p • {d.chunk_count} chunks •{' '}
                            <span
                              className={
                                d.status === 'indexed' ? 'text-status-success' : 'text-amber-500'
                              }
                            >
                              {d.status}
                            </span>
                          </p>
                          {d.error_message && (
                            <p className="text-[10px] text-status-error truncate">{d.error_message}</p>
                          )}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDelete(d.id);
                        }}
                        className="p-1 text-slate-400 hover:text-status-error"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {/* Right: Grounded RAG Q&A & Hybrid Search */}
          <div className="lg:col-span-8 glass-card p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="inline-flex rounded-xl border border-slate-200 dark:border-white/10 p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setMode('ask')}
                  className={`px-3.5 py-1.5 rounded-lg font-semibold inline-flex items-center gap-1.5 ${
                    mode === 'ask' ? 'brand-gradient-btn' : ''
                  }`}
                >
                  <Bot className="h-3.5 w-3.5" />
                  AI Document Q&A (Groq)
                </button>
                <button
                  type="button"
                  onClick={() => setMode('search')}
                  className={`px-3.5 py-1.5 rounded-lg font-semibold inline-flex items-center gap-1.5 ${
                    mode === 'search' ? 'brand-gradient-btn' : ''
                  }`}
                >
                  <Search className="h-3.5 w-3.5" />
                  Hybrid Search Inspector
                </button>
              </div>
              <span className="text-[11px] text-slate-400">
                {selectedDocIds.length > 0
                  ? `Filtering ${selectedDocIds.length} selected document(s)`
                  : 'Searching all project documents'}
              </span>
            </div>

            <form onSubmit={(e) => handleSubmit(e)} className="flex gap-2">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={
                  mode === 'ask'
                    ? 'Ask a question across your uploaded PDFs...'
                    : 'Inspect Semantic (ChromaDB) + Keyword (BM25) ranked chunks...'
                }
                className="flex-1 rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-4 py-2.5 text-xs"
              />
              <button
                type="submit"
                disabled={busy || !effectiveProjectId}
                className="brand-gradient-btn rounded-xl px-5 py-2.5 text-xs font-semibold inline-flex items-center gap-1.5"
              >
                {mode === 'ask' ? <Bot className="h-3.5 w-3.5" /> : <Search className="h-3.5 w-3.5" />}
                {busy ? 'Running...' : mode === 'ask' ? 'Ask' : 'Search'}
              </button>
            </form>

            {/* Starter Prompt Chips */}
            <div className="flex flex-wrap gap-2">
              {STARTER_QUESTIONS.map((sq) => (
                <button
                  key={sq}
                  type="button"
                  onClick={() => {
                    setQuery(sq);
                    handleSubmit(null, sq);
                  }}
                  className="rounded-full border border-plum-500/30 bg-plum-500/10 px-3 py-1 text-[11px] text-plum-900 dark:text-champagne-300 hover:bg-plum-500/20"
                >
                  {sq}
                </button>
              ))}
            </div>

            {/* Mode A: Grounded Q&A Response */}
            {mode === 'ask' && qaResult && (
              <div className="space-y-4 pt-2 border-t border-slate-200 dark:border-white/10">
                <div
                  className={`rounded-xl border p-4 space-y-2 ${
                    qaResult.found_in_documents
                      ? 'border-status-success/30 bg-status-success/5'
                      : 'border-amber-500/30 bg-amber-500/5'
                  }`}
                >
                  <div className="flex items-center gap-2 text-xs font-bold">
                    <BookOpen className="h-4 w-4 text-plum-500" />
                    <span>
                      {qaResult.found_in_documents
                        ? 'Grounded Answer from Uploaded Documents'
                        : 'Insufficient Evidence in Uploaded Documents'}
                    </span>
                  </div>
                  <p className="text-sm whitespace-pre-wrap leading-relaxed text-slate-800 dark:text-slate-100">
                    {qaResult.answer}
                  </p>
                </div>

                {qaResult.citations?.length > 0 && (
                  <div className="space-y-2.5">
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                      Source Citations & Excerpts ({qaResult.citations.length})
                    </p>
                    {qaResult.citations.map((hit, i) => (
                      <div
                        key={i}
                        className="rounded-xl border border-slate-200/80 dark:border-white/10 p-3.5 space-y-1.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-bold text-plum-500">
                            {hit.document_name}{' '}
                            {hit.page_number ? `(Page ${hit.page_number})` : `(Chunk ${hit.chunk_index})`}
                          </span>
                          <div className="flex items-center gap-2 text-[10px]">
                            <span className="rounded-full bg-champagne-400/15 px-2 py-0.5 text-champagne-500">
                              Semantic: {hit.semantic_score}
                            </span>
                            <span className="rounded-full bg-plum-500/15 px-2 py-0.5 text-champagne-400">
                              BM25: {hit.bm25_score}
                            </span>
                            <span className="rounded-full bg-plum-500/15 px-2 py-0.5 text-champagne-400 font-semibold">
                              RRF: {hit.score} ({hit.retrieval_method})
                            </span>
                          </div>
                        </div>
                        <p className="text-slate-600 dark:text-slate-300 leading-relaxed">
                          {hit.excerpt}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Mode B: Raw Hybrid Search Inspector */}
            {mode === 'search' && (
              <div className="space-y-3 pt-2 border-t border-slate-200 dark:border-white/10">
                {searchHits.length === 0 ? (
                  <p className="text-xs text-slate-400">
                    Run a search query to compare Semantic (ChromaDB) and Keyword (BM25) fused rankings.
                  </p>
                ) : (
                  searchHits.map((hit, i) => (
                    <div key={i} className="rounded-xl border border-slate-200/80 dark:border-white/10 p-4 space-y-1.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-plum-500">
                          {hit.document_name} {hit.page_number ? `• Page ${hit.page_number}` : `• Chunk ${hit.chunk_index}`}
                        </span>
                        <span className="text-[11px] text-slate-400">
                          RRF {hit.score} • Semantic {hit.semantic_score} • BM25 {hit.bm25_score} ({hit.retrieval_method})
                        </span>
                      </div>
                      <p className="text-slate-700 dark:text-slate-300 leading-relaxed">{hit.excerpt}</p>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
