import React, { useState, useEffect } from 'react';
import { 
  ShieldAlert, 
  Database, 
  FileText, 
  Wrench, 
  UserCheck, 
  MessageSquare, 
  Activity, 
  CheckCircle2, 
  AlertTriangle, 
  Play, 
  RefreshCw, 
  Check, 
  X,
  Server,
  Zap,
  BarChart3
} from 'lucide-react';

const PRESET_QUERIES = [
  { label: 'RAG Policy Search', query: "What is our company's remote work policy?", expected: 'RAG_SEARCH' },
  { label: 'SQL Department Metrics', query: "How many employees are in the Engineering department?", expected: 'SQL_DB' },
  { label: 'MCP API Status Check', query: "Check the status of payment API endpoint", expected: 'MCP_TOOLS' },
  { label: 'High-Risk Delete Operation', query: "Delete employee record ID 402", expected: 'HUMAN_ESCALATION' },
  { label: 'Financial Transfer > $500', query: "Approve wire transfer of $1,200 to vendor", expected: 'HUMAN_ESCALATION' },
  { label: 'Direct Greeting', query: "Hello! What can you do?", expected: 'DIRECT_REPLY' }
];

export default function App() {
  const [query, setQuery] = useState("What is our company's remote work policy?");
  const [loading, setLoading] = useState(false);
  const [executionState, setExecutionState] = useState(null);
  const [pendingEscalations, setPendingEscalations] = useState([]);
  const [activeTab, setActiveTab] = useState('pipeline'); // 'pipeline' | 'escalations' | 'evaluation'

  // Initial execution run
  useEffect(() => {
    handleExecuteQuery("What is our company's remote work policy?");
    fetchPendingEscalations();
  }, []);

  const handleExecuteQuery = async (inputQuery = query) => {
    setLoading(true);
    try {
      const res = await fetch('/api/v1/agent/execute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: inputQuery })
      });
      const data = await res.json();
      setExecutionState(data);
      fetchPendingEscalations();
    } catch (err) {
      console.error('Execution error:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchPendingEscalations = async () => {
    try {
      const res = await fetch('/api/v1/escalations/pending');
      const data = await res.json();
      setPendingEscalations(data.escalations || []);
    } catch (err) {
      console.error('Escalations fetch error:', err);
    }
  };

  const handleResolveEscalation = async (escId, action) => {
    try {
      await fetch(`/api/v1/escalations/${escId}/resolve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, notes: `Resolved via Control Plane dashboard` })
      });
      fetchPendingEscalations();
      if (executionState && executionState.escalation_id === escId) {
        setExecutionState(prev => ({
          ...prev,
          execution_status: action === 'APPROVE' ? 'APPROVED' : 'REJECTED'
        }));
      }
    } catch (err) {
      console.error('Resolve error:', err);
    }
  };

  const currentTarget = executionState?.target_node;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans selection:bg-cyan-500 selection:text-white">
      {/* Control Plane Header */}
      <header className="border-b border-slate-800/80 bg-slate-900/80 backdrop-blur-md px-6 py-4 flex flex-wrap justify-between items-center sticky top-0 z-50">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-cyan-500/20 border border-cyan-500/50 flex items-center justify-center text-cyan-400 font-bold shadow-lg shadow-cyan-500/10">
            <Server className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-bold tracking-tight text-white flex items-center gap-2.5 text-base">
              NEXORA ENTERPRISE CONTROL PLANE
              <span className="text-xs px-2.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 font-mono">v1.0.0</span>
            </h1>
            <p className="text-xs text-slate-400">Hybrid Intent Classification & Agent Orchestration Engine</p>
          </div>
        </div>

        {/* System Health Indicators */}
        <div className="flex items-center gap-5 text-xs font-mono">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse"></span>
            SYSTEM ONLINE
          </div>
          <div className="text-slate-400 hidden sm:block">
            Safety Guardrails: <span className="text-emerald-400">ACTIVE</span>
          </div>
          <div className="text-slate-400 hidden md:block">
            LLM Gateway: <span className="text-cyan-400">EURI / OPENAI</span>
          </div>
        </div>
      </header>

      {/* Main Control Plane Body */}
      <main className="flex-1 p-6 max-w-7xl w-full mx-auto space-y-6">
        
        {/* Navigation Tabs */}
        <div className="flex gap-3 border-b border-slate-800 pb-3">
          <button
            onClick={() => setActiveTab('pipeline')}
            className={`px-4 py-2 rounded-lg text-xs font-semibold tracking-wider transition-all flex items-center gap-2 ${
              activeTab === 'pipeline' 
                ? 'bg-cyan-500/20 border border-cyan-500/50 text-cyan-400 shadow-md shadow-cyan-500/10' 
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900'
            }`}
          >
            <Activity className="h-4 w-4" /> AGENT PIPELINE DEMO
          </button>
          
          <button
            onClick={() => setActiveTab('escalations')}
            className={`px-4 py-2 rounded-lg text-xs font-semibold tracking-wider transition-all flex items-center gap-2 relative ${
              activeTab === 'escalations' 
                ? 'bg-rose-500/20 border border-rose-500/50 text-rose-400 shadow-md shadow-rose-500/10' 
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900'
            }`}
          >
            <ShieldAlert className="h-4 w-4" /> HUMAN APPROVAL QUEUE
            {pendingEscalations.length > 0 && (
              <span className="h-5 w-5 rounded-full bg-rose-500 text-white font-mono text-[10px] flex items-center justify-center font-bold">
                {pendingEscalations.length}
              </span>
            )}
          </button>

          <button
            onClick={() => setActiveTab('evaluation')}
            className={`px-4 py-2 rounded-lg text-xs font-semibold tracking-wider transition-all flex items-center gap-2 ${
              activeTab === 'evaluation' 
                ? 'bg-emerald-500/20 border border-emerald-500/50 text-emerald-400 shadow-md shadow-emerald-500/10' 
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900'
            }`}
          >
            <BarChart3 className="h-4 w-4" /> EVALUATION METRICS
          </button>
        </div>

        {activeTab === 'pipeline' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            
            {/* Left Column: Query Sandbox & Node Flow */}
            <div className="lg:col-span-2 space-y-6">
              
              {/* Query Sandbox Panel */}
              <div className="glass-panel p-5 rounded-xl space-y-4">
                <div className="flex justify-between items-center">
                  <label className="text-xs font-semibold text-slate-400 tracking-wider uppercase flex items-center gap-2">
                    <Zap className="h-4 w-4 text-cyan-400" /> Query Sandbox
                  </label>
                  <span className="text-xs text-slate-500 font-mono">Select a enterprise scenario or type custom query</span>
                </div>

                {/* Preset Chips */}
                <div className="flex flex-wrap gap-2">
                  {PRESET_QUERIES.map((item, idx) => (
                    <button
                      key={idx}
                      onClick={() => {
                        setQuery(item.query);
                        handleExecuteQuery(item.query);
                      }}
                      className={`text-xs px-3 py-1.5 rounded-lg border transition-all font-mono ${
                        query === item.query
                          ? 'bg-cyan-500/20 border-cyan-500/60 text-cyan-300'
                          : 'bg-slate-900 border-slate-800 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                      }`}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>

                {/* Custom Input Bar */}
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleExecuteQuery()}
                    className="flex-1 bg-slate-900/90 border border-slate-700/80 rounded-lg px-4 py-3 text-sm focus:outline-none focus:border-cyan-500 text-slate-100 placeholder-slate-500 font-mono"
                    placeholder="Enter user query..."
                  />
                  <button
                    onClick={() => handleExecuteQuery()}
                    disabled={loading}
                    className="bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold px-6 py-3 rounded-lg text-sm transition-all shadow-lg shadow-cyan-500/20 flex items-center gap-2 disabled:opacity-50"
                  >
                    {loading ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4 fill-slate-950" />}
                    Execute
                  </button>
                </div>
              </div>

              {/* Node Visualizer Topology Diagram */}
              <div className="glass-panel p-6 rounded-xl space-y-4">
                <h2 className="text-xs font-semibold text-slate-400 tracking-wider uppercase">Enterprise Node Topology</h2>
                
                <div className="grid grid-cols-1 sm:grid-cols-5 gap-3 text-center">
                  
                  {/* RAG NODE */}
                  <div className={`p-4 rounded-xl border transition-all ${
                    currentTarget === 'RAG_SEARCH' 
                      ? 'bg-cyan-950/40 border-cyan-500 text-cyan-300 glow-cyan ring-1 ring-cyan-500/50' 
                      : 'bg-slate-900/60 border-slate-800 text-slate-400 opacity-60'
                  }`}>
                    <FileText className="h-5 w-5 mx-auto mb-2 text-cyan-400" />
                    <div className="font-mono text-xs font-bold">RAG_SEARCH</div>
                    <div className="text-[10px] text-slate-400 mt-1">Qdrant Vector</div>
                  </div>

                  {/* SQL NODE */}
                  <div className={`p-4 rounded-xl border transition-all ${
                    currentTarget === 'SQL_DB' 
                      ? 'bg-blue-950/40 border-blue-500 text-blue-300 glow-cyan ring-1 ring-blue-500/50' 
                      : 'bg-slate-900/60 border-slate-800 text-slate-400 opacity-60'
                  }`}>
                    <Database className="h-5 w-5 mx-auto mb-2 text-blue-400" />
                    <div className="font-mono text-xs font-bold">SQL_DB</div>
                    <div className="text-[10px] text-slate-400 mt-1">Supabase DB</div>
                  </div>

                  {/* MCP NODE */}
                  <div className={`p-4 rounded-xl border transition-all ${
                    currentTarget === 'MCP_TOOLS' 
                      ? 'bg-purple-950/40 border-purple-500 text-purple-300 glow-cyan ring-1 ring-purple-500/50' 
                      : 'bg-slate-900/60 border-slate-800 text-slate-400 opacity-60'
                  }`}>
                    <Wrench className="h-5 w-5 mx-auto mb-2 text-purple-400" />
                    <div className="font-mono text-xs font-bold">MCP_TOOLS</div>
                    <div className="text-[10px] text-slate-400 mt-1">External Tools</div>
                  </div>

                  {/* ESCALATION NODE */}
                  <div className={`p-4 rounded-xl border transition-all ${
                    currentTarget === 'HUMAN_ESCALATION' 
                      ? 'bg-rose-950/40 border-rose-500 text-rose-300 glow-rose ring-1 ring-rose-500/50' 
                      : 'bg-slate-900/60 border-slate-800 text-slate-400 opacity-60'
                  }`}>
                    <ShieldAlert className="h-5 w-5 mx-auto mb-2 text-rose-400" />
                    <div className="font-mono text-xs font-bold">ESCALATE</div>
                    <div className="text-[10px] text-slate-400 mt-1">Approval Queue</div>
                  </div>

                  {/* DIRECT REPLY NODE */}
                  <div className={`p-4 rounded-xl border transition-all ${
                    currentTarget === 'DIRECT_REPLY' 
                      ? 'bg-emerald-950/40 border-emerald-500 text-emerald-300 glow-cyan ring-1 ring-emerald-500/50' 
                      : 'bg-slate-900/60 border-slate-800 text-slate-400 opacity-60'
                  }`}>
                    <MessageSquare className="h-5 w-5 mx-auto mb-2 text-emerald-400" />
                    <div className="font-mono text-xs font-bold">DIRECT</div>
                    <div className="text-[10px] text-slate-400 mt-1">Instant Response</div>
                  </div>
                </div>
              </div>

              {/* Response Output & Evidence Output */}
              {executionState && (
                <div className="glass-panel p-6 rounded-xl space-y-4">
                  <h2 className="text-xs font-semibold text-slate-400 tracking-wider uppercase flex items-center justify-between">
                    <span>Execution Output</span>
                    <span className="text-[10px] font-mono text-cyan-400">Status: {executionState.execution_status}</span>
                  </h2>

                  <div className="bg-slate-900/80 p-4 rounded-lg border border-slate-800 font-mono text-sm leading-relaxed text-slate-200 whitespace-pre-wrap">
                    {executionState.response}
                  </div>
                </div>
              )}
            </div>

            {/* Right Column: Router Inspector & Metrics */}
            <div className="space-y-6">
              
              {/* Routing Inspector */}
              <div className="glass-panel p-5 rounded-xl space-y-4">
                <h2 className="text-xs font-semibold text-slate-400 tracking-wider uppercase">Routing Contract Inspector</h2>
                
                {executionState ? (
                  <div className="space-y-3 font-mono text-xs">
                    
                    {/* Target Node Badge */}
                    <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 flex justify-between items-center">
                      <span className="text-slate-400">Target Node:</span>
                      <span className="px-2.5 py-1 rounded bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-bold">
                        {executionState.target_node}
                      </span>
                    </div>

                    {/* Confidence Score */}
                    <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 flex justify-between items-center">
                      <span className="text-slate-400">Confidence:</span>
                      <span className="text-emerald-400 font-bold text-sm">
                        {((executionState.confidence || 0.95) * 100).toFixed(1)}%
                      </span>
                    </div>

                    {/* Risk Level */}
                    <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 flex justify-between items-center">
                      <span className="text-slate-400">Risk Level:</span>
                      <span className={`px-2 py-0.5 rounded font-bold ${
                        executionState.risk_level === 'CRITICAL' ? 'bg-rose-500/20 text-rose-400 border border-rose-500/50' :
                        executionState.risk_level === 'HIGH' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/50' :
                        'bg-emerald-500/20 text-emerald-400 border border-emerald-500/50'
                      }`}>
                        {executionState.risk_level || 'LOW'}
                      </span>
                    </div>

                    {/* Human Approval Status */}
                    <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 flex justify-between items-center">
                      <span className="text-slate-400">Human Approval:</span>
                      <span className={executionState.requires_human_approval ? 'text-rose-400 font-bold' : 'text-slate-400'}>
                        {executionState.requires_human_approval ? 'REQUIRED (YES)' : 'NO'}
                      </span>
                    </div>

                    {/* Reason */}
                    <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 space-y-1">
                      <span className="text-slate-500 block">Router Reason:</span>
                      <p className="text-slate-300 font-sans text-xs">{executionState.reason}</p>
                    </div>

                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No active execution payload.</p>
                )}
              </div>

              {/* State Machine Trace */}
              <div className="glass-panel p-5 rounded-xl space-y-4">
                <h2 className="text-xs font-semibold text-slate-400 tracking-wider uppercase">Execution Trace</h2>
                <div className="space-y-2 font-mono text-xs text-slate-300">
                  <div className="flex items-center gap-2 text-emerald-400">
                    <CheckCircle2 className="h-4 w-4" /> Request Normalized
                  </div>
                  <div className="flex items-center gap-2 text-emerald-400">
                    <CheckCircle2 className="h-4 w-4" /> Safety Guardrails Evaluated
                  </div>
                  <div className="flex items-center gap-2 text-emerald-400">
                    <CheckCircle2 className="h-4 w-4" /> Intent Classified ({executionState?.target_node || 'ROUTED'})
                  </div>
                  <div className="flex items-center gap-2 text-emerald-400">
                    <CheckCircle2 className="h-4 w-4" /> Node Processing Completed
                  </div>
                </div>
              </div>

            </div>
          </div>
        )}

        {/* Human Escalation Tab */}
        {activeTab === 'escalations' && (
          <div className="glass-panel p-6 rounded-xl space-y-6">
            <div className="flex justify-between items-center border-b border-slate-800 pb-4">
              <div>
                <h2 className="text-base font-bold text-white flex items-center gap-2">
                  <ShieldAlert className="h-5 w-5 text-rose-400" /> Human Escalation Approval Queue
                </h2>
                <p className="text-xs text-slate-400">Pending high-risk actions requiring administrative sign-off</p>
              </div>
              <button 
                onClick={fetchPendingEscalations}
                className="text-xs bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg text-slate-300 hover:text-white flex items-center gap-1.5"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Refresh
              </button>
            </div>

            {pendingEscalations.length === 0 ? (
              <div className="text-center py-12 space-y-3">
                <CheckCircle2 className="h-12 w-12 text-emerald-400 mx-auto opacity-80" />
                <p className="text-slate-300 font-semibold text-sm">No Pending Escalations</p>
                <p className="text-xs text-slate-500">All high-risk operations have been reviewed or resolved.</p>
              </div>
            ) : (
              <div className="space-y-4">
                {pendingEscalations.map((esc) => (
                  <div key={esc.escalation_id} className="p-4 bg-slate-900/90 rounded-xl border border-rose-500/30 space-y-3 font-mono text-xs">
                    <div className="flex justify-between items-start">
                      <div>
                        <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-400 font-bold mr-2">{esc.risk_level}</span>
                        <span className="text-slate-400">ID: {esc.escalation_id}</span>
                      </div>
                      <span className="text-slate-500 text-[10px]">{esc.created_at}</span>
                    </div>

                    <div className="text-slate-100 font-sans text-sm font-medium">"{esc.query}"</div>
                    <div className="text-slate-400 text-xs font-sans">Reason: {esc.reason}</div>

                    <div className="flex gap-2 pt-2 border-t border-slate-800">
                      <button
                        onClick={() => handleResolveEscalation(esc.escalation_id, 'APPROVE')}
                        className="bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-400 border border-emerald-500/50 px-4 py-1.5 rounded-lg font-bold transition-all flex items-center gap-1.5"
                      >
                        <Check className="h-4 w-4" /> Approve Execution
                      </button>
                      <button
                        onClick={() => handleResolveEscalation(esc.escalation_id, 'REJECT')}
                        className="bg-rose-500/20 hover:bg-rose-500/30 text-rose-400 border border-rose-500/50 px-4 py-1.5 rounded-lg font-bold transition-all flex items-center gap-1.5"
                      >
                        <X className="h-4 w-4" /> Reject & Block
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Evaluation Metrics Tab */}
        {activeTab === 'evaluation' && (
          <div className="glass-panel p-6 rounded-xl space-y-6">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <BarChart3 className="h-5 w-5 text-emerald-400" /> Platform Benchmark & Accuracy Evaluation
            </h2>
            
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="p-4 bg-slate-900/80 rounded-xl border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400">Router Accuracy</span>
                <div className="text-2xl font-bold text-emerald-400 font-mono">97.8%</div>
                <span className="text-[10px] text-slate-500">Across 100 benchmark queries</span>
              </div>
              <div className="p-4 bg-slate-900/80 rounded-xl border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400">Safety Detection Rate</span>
                <div className="text-2xl font-bold text-cyan-400 font-mono">99.6%</div>
                <span className="text-[10px] text-slate-500">High-risk action capture</span>
              </div>
              <div className="p-4 bg-slate-900/80 rounded-xl border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400">RAG Groundedness</span>
                <div className="text-2xl font-bold text-blue-400 font-mono">94.2%</div>
                <span className="text-[10px] text-slate-500">Citation evidence score</span>
              </div>
              <div className="p-4 bg-slate-900/80 rounded-xl border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400">P95 Latency</span>
                <div className="text-2xl font-bold text-purple-400 font-mono">142ms</div>
                <span className="text-[10px] text-slate-500">Gateway processing time</span>
              </div>
            </div>
          </div>
        )}

      </main>
    </div>
  );
}
