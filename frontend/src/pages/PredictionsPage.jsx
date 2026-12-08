import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Cpu, Download, GitCompare, Loader2, Play, Trash2, UploadCloud } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { PlotlyChart } from '../components/common/PlotlyChart';
import { useProject } from '../context/ProjectContext';
import { datasetService } from '../services/datasetService';
import { analystService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

const DEFAULT_ALGORITHMS = {
  regression: [
    { id: 'linear_regression', label: 'Linear Regression' },
    { id: 'decision_tree', label: 'Decision Tree Regressor' },
    { id: 'random_forest', label: 'Random Forest Regressor' },
    { id: 'knn', label: 'K-Nearest Neighbors Regressor' },
  ],
  classification: [
    { id: 'logistic_regression', label: 'Logistic Regression' },
    { id: 'decision_tree', label: 'Decision Tree' },
    { id: 'random_forest', label: 'Random Forest' },
    { id: 'knn', label: 'K-Nearest Neighbors' },
    { id: 'svm', label: 'Support Vector Machine (SVM)' },
  ],
  clustering: [{ id: 'kmeans', label: 'K-Means Clustering' }],
};

function inferTaskFromColumn(colMeta) {
  if (!colMeta) return 'regression';
  if (colMeta.semantic_type === 'numeric' && (colMeta.unique_count || 0) > 10) {
    return 'regression';
  }
  return 'classification';
}

export function PredictionsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { projects, activeProjectId, selectProject, loading: projectsLoading } = useProject();
  const urlProjectId = searchParams.get('projectId');
  const effectiveProjectId = urlProjectId ? Number(urlProjectId) : activeProjectId;

  const [algorithmsMap, setAlgorithmsMap] = useState(DEFAULT_ALGORITHMS);
  const [datasets, setDatasets] = useState([]);
  const [predictions, setPredictions] = useState([]);
  const [selectedDsId, setSelectedDsId] = useState('');
  const [taskType, setTaskType] = useState('regression');
  const [algorithm, setAlgorithm] = useState('random_forest');
  const [targetCol, setTargetCol] = useState('');
  const [selectedFeatures, setSelectedFeatures] = useState([]);
  const [nClusters, setNClusters] = useState(3);
  const [testSize, setTestSize] = useState(0.25);
  const [pageLoading, setPageLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (urlProjectId && Number(urlProjectId) !== activeProjectId) {
      selectProject(Number(urlProjectId));
    }
  }, [urlProjectId, activeProjectId, selectProject]);

  useEffect(() => {
    analystService
      .getMLAlgorithms()
      .then((res) => {
        if (res?.regression && res?.classification) {
          setAlgorithmsMap(res);
        }
      })
      .catch(() => {});
  }, []);

  const syncDatasetSelection = useCallback((ds) => {
    if (!ds) return;
    const cols = ds.columns || [];
    if (cols.length > 0) {
      const defaultTarget = cols[cols.length - 1];
      const detectedTask = inferTaskFromColumn(defaultTarget);
      setTargetCol(defaultTarget.name);
      setTaskType(detectedTask);
      setAlgorithm(DEFAULT_ALGORITHMS[detectedTask][0].id);
      setSelectedFeatures(cols.filter((c) => c.name !== defaultTarget.name).map((c) => c.name));
    } else {
      setTargetCol('');
      setSelectedFeatures([]);
    }
  }, []);

  const loadData = useCallback(async () => {
    if (!effectiveProjectId) {
      setDatasets([]);
      setPredictions([]);
      setPageLoading(false);
      return;
    }
    setPageLoading(true);
    try {
      const [dsList, predList] = await Promise.all([
        datasetService.listDatasets({ projectId: effectiveProjectId }),
        analystService.listPredictions(effectiveProjectId),
      ]);
      const safeDs = dsList || [];
      setDatasets(safeDs);
      setPredictions(predList || []);
      if (safeDs.length > 0) {
        setSelectedDsId((prev) => {
          const existing = safeDs.find((d) => String(d.id) === String(prev));
          const chosen = existing || safeDs[0];
          if (!existing) syncDatasetSelection(chosen);
          return String(chosen.id);
        });
      } else {
        setSelectedDsId('');
      }
      setError('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load ML workspace.'));
    } finally {
      setPageLoading(false);
    }
  }, [effectiveProjectId, syncDatasetSelection]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const selectedDataset = datasets.find((d) => String(d.id) === String(selectedDsId));
  const columns = selectedDataset?.columns || [];
  const numericCols = columns.filter((c) => c.semantic_type === 'numeric');
  const categoricalCols = columns.filter((c) => c.semantic_type !== 'numeric');

  const handleDatasetChange = (newId) => {
    setSelectedDsId(newId);
    const ds = datasets.find((d) => String(d.id) === String(newId));
    syncDatasetSelection(ds);
  };

  const handleTargetChange = (newTarget) => {
    setTargetCol(newTarget);
    const colMeta = columns.find((c) => c.name === newTarget);
    if (taskType !== 'clustering' && colMeta) {
      const detected = inferTaskFromColumn(colMeta);
      setTaskType(detected);
      const list = algorithmsMap[detected] || DEFAULT_ALGORITHMS[detected];
      setAlgorithm(list[0].id);
    }
    setSelectedFeatures(columns.filter((c) => c.name !== newTarget).map((c) => c.name));
  };

  const handleTaskChange = (newTask) => {
    setTaskType(newTask);
    const list = algorithmsMap[newTask] || DEFAULT_ALGORITHMS[newTask];
    setAlgorithm(list[0].id);
  };

  const toggleFeature = (colName) => {
    setSelectedFeatures((prev) =>
      prev.includes(colName) ? prev.filter((c) => c !== colName) : [...prev, colName]
    );
  };

  const handleRun = async (e) => {
    e.preventDefault();
    if (!effectiveProjectId || !selectedDsId) return;
    setBusy(true);
    setError('');
    try {
      await analystService.runPrediction({
        project_id: effectiveProjectId,
        dataset_id: Number(selectedDsId),
        task_type: taskType,
        algorithm,
        target_column: taskType === 'clustering' ? null : targetCol,
        feature_columns: selectedFeatures,
        n_clusters: Number(nClusters),
        test_size: Number(testSize),
      });
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Model training failed.'));
    } finally {
      setBusy(false);
    }
  };

  const handleCompareAll = async () => {
    if (!effectiveProjectId || !selectedDsId || taskType === 'clustering') return;
    setComparing(true);
    setError('');
    try {
      await analystService.compareModels({
        project_id: effectiveProjectId,
        dataset_id: Number(selectedDsId),
        task_type: taskType,
        target_column: targetCol,
        feature_columns: selectedFeatures,
        test_size: Number(testSize),
      });
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Model comparison failed.'));
    } finally {
      setComparing(false);
    }
  };

  const algoOptions = algorithmsMap[taskType] || DEFAULT_ALGORITHMS[taskType] || [];

  return (
    <DashboardLayout
      title="ML Predictions & Model Comparison"
      subtitle="Train Scikit-learn Classification, Regression, and Clustering models with leakage-free preprocessing"
    >
      <div className="space-y-6">
        <div className="glass-card p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs font-semibold">
            <Cpu className="h-4 w-4 text-plum-500 dark:text-champagne-400" />
            <span>Project ML Scope</span>
          </div>
          <select
            value={effectiveProjectId || ''}
            onChange={(e) => selectProject(Number(e.target.value))}
            className="rounded-xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-50 dark:bg-plum-900 px-3.5 py-2 text-xs font-medium min-w-[240px]"
          >
            {projects.length === 0 && <option value="">No projects available</option>}
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-xs text-status-error">
            {error}
          </div>
        )}

        {pageLoading || projectsLoading ? (
          <div className="glass-card p-10 text-center text-sm text-ink-500 flex items-center justify-center gap-2">
            <Loader2 className="h-4 w-4 animate-spin text-champagne-400" />
            Loading datasets and ML models...
          </div>
        ) : datasets.length === 0 ? (
          <div className="glass-card p-10 text-center space-y-3">
            <UploadCloud className="h-8 w-8 text-champagne-400 mx-auto" />
            <p className="text-sm font-semibold">No datasets in this project yet</p>
            <p className="text-xs text-ink-500 dark:text-ink-400">
              Upload a CSV or Excel dataset first to train and evaluate Machine Learning models.
            </p>
            <button
              type="button"
              onClick={() => navigate('/datasets')}
              className="brand-gradient-btn rounded-xl px-4 py-2 text-xs font-semibold"
            >
              Go to Dataset Upload
            </button>
          </div>
        ) : (
          <>
            {/* Column Type Summary */}
            {selectedDataset && (
              <div className="glass-card p-4 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                <div>
                  <span className="font-bold text-champagne-600 dark:text-champagne-400">
                    Numerical Columns ({numericCols.length}):{' '}
                  </span>
                  <span className="text-ink-700 dark:text-ivory-200">
                    {numericCols.map((c) => c.name).join(', ') || 'None'}
                  </span>
                </div>
                <div>
                  <span className="font-bold text-plum-500 dark:text-champagne-300">
                    Categorical / Other Columns ({categoricalCols.length}):{' '}
                  </span>
                  <span className="text-ink-700 dark:text-ivory-200">
                    {categoricalCols.map((c) => c.name).join(', ') || 'None'}
                  </span>
                </div>
              </div>
            )}

            {/* Training & Model Comparison Controls */}
            <form onSubmit={handleRun} className="glass-card p-6 space-y-4 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
                <div>
                  <label className="block font-semibold mb-1">Dataset</label>
                  <select
                    value={selectedDsId}
                    onChange={(e) => handleDatasetChange(e.target.value)}
                    className="iflow-input text-xs py-2"
                  >
                    {datasets.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name} ({d.row_count} rows)
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold mb-1">ML Task (Auto-detected)</label>
                  <select
                    value={taskType}
                    onChange={(e) => handleTaskChange(e.target.value)}
                    className="iflow-input text-xs py-2"
                  >
                    <option value="regression">Regression</option>
                    <option value="classification">Classification</option>
                    <option value="clustering">Clustering</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold mb-1">Algorithm</label>
                  <select
                    value={algorithm}
                    onChange={(e) => setAlgorithm(e.target.value)}
                    className="iflow-input text-xs py-2"
                  >
                    {algoOptions.map((alg) => (
                      <option key={alg.id} value={alg.id}>
                        {alg.label}
                      </option>
                    ))}
                  </select>
                </div>
                {taskType === 'clustering' ? (
                  <div>
                    <label className="block font-semibold mb-1">Clusters (k)</label>
                    <input
                      type="number"
                      min={2}
                      max={8}
                      value={nClusters}
                      onChange={(e) => setNClusters(e.target.value)}
                      className="iflow-input text-xs py-2"
                    />
                  </div>
                ) : (
                  <div>
                    <label className="block font-semibold mb-1">Target Column</label>
                    <select
                      value={targetCol}
                      onChange={(e) => handleTargetChange(e.target.value)}
                      className="iflow-input text-xs py-2"
                    >
                      {columns.map((c) => (
                        <option key={c.name} value={c.name}>
                          {c.name} ({c.semantic_type})
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div>
                  <label className="block font-semibold mb-1">
                    Test Split ({Math.round(testSize * 100)}%)
                  </label>
                  <select
                    value={testSize}
                    onChange={(e) => setTestSize(Number(e.target.value))}
                    disabled={taskType === 'clustering'}
                    className="iflow-input text-xs py-2 disabled:opacity-40"
                  >
                    <option value={0.2}>80% Train / 20% Test</option>
                    <option value={0.25}>75% Train / 25% Test</option>
                    <option value={0.3}>70% Train / 30% Test</option>
                  </select>
                </div>
              </div>

              {/* Feature Column Selection */}
              <div>
                <label className="block font-semibold mb-1.5">
                  Feature Columns ({selectedFeatures.length} selected)
                </label>
                <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto p-2 rounded-xl border border-ink-900/10 dark:border-ivory-100/10">
                  {columns
                    .filter((c) => taskType === 'clustering' || c.name !== targetCol)
                    .map((c) => {
                      const active = selectedFeatures.includes(c.name);
                      return (
                        <button
                          key={c.name}
                          type="button"
                          onClick={() => toggleFeature(c.name)}
                          className={`px-2.5 py-1 rounded-lg text-[11px] border transition-colors ${
                            active
                              ? 'bg-plum-500/15 border-plum-500/40 text-plum-900 dark:text-champagne-200 font-semibold'
                              : 'border-ink-900/10 dark:border-ivory-100/10 text-ink-500'
                          }`}
                        >
                          {c.name}
                        </button>
                      );
                    })}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="submit"
                  disabled={busy || comparing || !selectedDsId}
                  className="brand-gradient-btn rounded-xl py-2.5 px-5 font-semibold inline-flex items-center gap-1.5"
                >
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                  {busy ? 'Preprocessing & Training...' : 'Train & Evaluate Model'}
                </button>
                {taskType !== 'clustering' && (
                  <button
                    type="button"
                    disabled={busy || comparing || !selectedDsId}
                    onClick={handleCompareAll}
                    className="rounded-xl border border-champagne-400/40 bg-champagne-400/15 text-ink-900 dark:text-champagne-200 py-2.5 px-5 font-semibold inline-flex items-center gap-1.5 hover:bg-champagne-400/25 disabled:opacity-50"
                  >
                    {comparing ? <Loader2 className="h-4 w-4 animate-spin" /> : <GitCompare className="h-4 w-4" />}
                    {comparing ? 'Comparing All Algorithms...' : `Compare All ${taskType} Models`}
                  </button>
                )}
              </div>
            </form>

            {/* Saved Model Results & Visualizations */}
            <div className="space-y-6">
              {predictions.length === 0 ? (
                <div className="glass-card p-10 text-center text-sm text-ink-500">
                  No ML models trained in this project yet. Select a target column and run training above.
                </div>
              ) : (
                predictions.map((pred) => (
                  <div key={pred.id} className="glass-card p-6 space-y-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h3 className="font-display text-lg font-bold">{pred.title}</h3>
                        <p className="text-xs text-ink-500 dark:text-ink-400">
                          {pred.algorithm} • {new Date(pred.created_at).toLocaleString()}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        {pred.predictions_preview?.length > 0 && (
                          <button
                            type="button"
                            onClick={() => analystService.exportPredictionCsv(pred.id, pred.task_type)}
                            className="inline-flex items-center gap-1.5 rounded-xl border border-status-success/35 bg-status-success/10 px-3 py-1.5 text-xs font-semibold text-status-success"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Download CSV
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={async () => {
                            await analystService.deletePrediction(pred.id);
                            await loadData();
                          }}
                          className="p-1.5 text-ink-500 hover:text-status-error"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>

                    {pred.plain_summary && (
                      <div className="rounded-xl border border-champagne-400/30 bg-champagne-400/10 p-3.5 text-xs text-ink-900 dark:text-ivory-100 leading-relaxed">
                        {pred.plain_summary}
                      </div>
                    )}

                    {/* Metrics Strip */}
                    <div className="flex flex-wrap gap-3 text-xs">
                      {Object.entries(pred.metrics || {}).map(([k, v]) => (
                        <div
                          key={k}
                          className="rounded-xl bg-ivory-100 dark:bg-plum-900 px-3.5 py-2 border border-ink-900/10 dark:border-ivory-100/10"
                        >
                          <span className="text-ink-500 uppercase text-[10px]">{k}: </span>
                          <span className="font-bold text-plum-500 dark:text-champagne-400">{String(v)}</span>
                        </div>
                      ))}
                    </div>

                    {/* Model Comparison Table */}
                    {pred.comparison?.length > 0 && (
                      <div className="overflow-x-auto rounded-xl border border-ink-900/10 dark:border-ivory-100/10">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-ivory-100 dark:bg-plum-900 border-b border-ink-900/10 dark:border-ivory-100/10">
                            <tr>
                              {Object.keys(pred.comparison[0])
                                .filter((k) => k !== 'algorithm_key')
                                .map((col) => (
                                  <th key={col} className="px-3.5 py-2.5 font-semibold uppercase text-[10px]">
                                    {col}
                                  </th>
                                ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-ink-900/10 dark:divide-ivory-100/10">
                            {pred.comparison.map((row, idx) => (
                              <tr key={idx} className={idx === 0 ? 'bg-status-success/10 font-semibold' : ''}>
                                {Object.keys(pred.comparison[0])
                                  .filter((k) => k !== 'algorithm_key')
                                  .map((col) => (
                                    <td key={col} className="px-3.5 py-2">
                                      {String(row[col])}
                                    </td>
                                  ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                    {/* Plotly Evaluation Charts */}
                    {(pred.charts?.primary || pred.charts?.secondary || pred.charts?.comparison) && (
                      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                        {pred.charts?.comparison && (
                          <div className="rounded-xl border border-ink-900/10 dark:border-ivory-100/10 p-4">
                            <PlotlyChart
                              data={pred.charts.comparison.data}
                              layout={pred.charts.comparison.layout}
                              className="w-full h-64"
                            />
                          </div>
                        )}
                        {pred.charts?.primary && (
                          <div className="rounded-xl border border-ink-900/10 dark:border-ivory-100/10 p-4">
                            <PlotlyChart
                              data={pred.charts.primary.data}
                              layout={pred.charts.primary.layout}
                              className="w-full h-64"
                            />
                          </div>
                        )}
                        {pred.charts?.secondary && (
                          <div className="rounded-xl border border-ink-900/10 dark:border-ivory-100/10 p-4">
                            <PlotlyChart
                              data={pred.charts.secondary.data}
                              layout={pred.charts.secondary.layout}
                              className="w-full h-64"
                            />
                          </div>
                        )}
                      </div>
                    )}

                    {/* Predictions Preview Table */}
                    {pred.predictions_preview?.length > 0 && (
                      <div className="space-y-2">
                        <p className="text-xs font-bold uppercase tracking-wider text-ink-500">
                          Sample Test Predictions ({pred.predictions_preview.length} rows)
                        </p>
                        <div className="overflow-x-auto rounded-xl border border-ink-900/10 dark:border-ivory-100/10 max-h-56">
                          <table className="w-full text-left text-xs">
                            <thead className="bg-ivory-100 dark:bg-plum-900 border-b border-ink-900/10 dark:border-ivory-100/10">
                              <tr>
                                {Object.keys(pred.predictions_preview[0]).map((c) => (
                                  <th key={c} className="px-3 py-2 font-semibold">
                                    {c}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-ink-900/10 dark:divide-ivory-100/10">
                              {pred.predictions_preview.map((r, i) => (
                                <tr key={i}>
                                  {Object.keys(pred.predictions_preview[0]).map((c) => (
                                    <td key={c} className="px-3 py-1.5">
                                      {String(r[c])}
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
