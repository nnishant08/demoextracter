import { useState, useEffect, useRef } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import mermaid from 'mermaid'

const TABS = [
  { key: 'report', label: 'Report' },
  { key: 'workflow', label: 'Workflow' },
  { key: 'capabilities', label: 'Capabilities' },
  { key: 'personas', label: 'Personas' },
]

export default function ResultsView({ results, onNewSearch }) {
  const [activeTab, setActiveTab] = useState('report')

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Analysis Results</h2>
          <p className="text-gray-500 mt-1">
            {results.metadata?.title} — {results.scene_count} scenes analyzed
          </p>
        </div>
        <button
          onClick={onNewSearch}
          className="px-4 py-2 text-sm font-medium text-blue-600 hover:text-blue-700 border border-blue-200 rounded-lg hover:bg-blue-50 transition-colors"
        >
          New Analysis
        </button>
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-200 mb-6">
        <nav className="flex gap-0">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`px-5 py-3 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab.key
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab content */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-8">
        {activeTab === 'report' && <ReportTab markdown={results.report_markdown} />}
        {activeTab === 'workflow' && <WorkflowTab mermaidCode={results.workflow_mermaid} />}
        {activeTab === 'capabilities' && <CapabilitiesTab capabilities={results.synthesis?.capabilities} />}
        {activeTab === 'personas' && <PersonasTab personas={results.synthesis?.personas} />}
      </div>
    </div>
  )
}


function ReportTab({ markdown }) {
  if (!markdown) return <p className="text-gray-500">No report available.</p>

  return (
    <div className="report-content prose max-w-none">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{markdown}</ReactMarkdown>
    </div>
  )
}


function WorkflowTab({ mermaidCode }) {
  const containerRef = useRef(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!mermaidCode || !containerRef.current) return

    mermaid.initialize({ startOnLoad: false, theme: 'default', securityLevel: 'loose' })

    const renderDiagram = async () => {
      try {
        const id = `mermaid-${Date.now()}`
        const { svg } = await mermaid.render(id, mermaidCode)
        containerRef.current.innerHTML = svg
        setError(null)
      } catch (err) {
        setError(err.message)
      }
    }

    renderDiagram()
  }, [mermaidCode])

  if (!mermaidCode) return <p className="text-gray-500">No workflow diagram available.</p>

  return (
    <div>
      {error && (
        <div className="mb-4 p-3 bg-yellow-50 border border-yellow-200 rounded-lg text-yellow-700 text-sm">
          Mermaid rendering error: {error}
        </div>
      )}
      <div ref={containerRef} className="overflow-x-auto" />
      <details className="mt-6">
        <summary className="text-sm text-gray-500 cursor-pointer hover:text-gray-700">
          View Mermaid source
        </summary>
        <pre className="mt-2 bg-gray-900 text-gray-100 rounded-lg p-4 text-sm overflow-x-auto">
          {mermaidCode}
        </pre>
      </details>
    </div>
  )
}


function CapabilitiesTab({ capabilities }) {
  if (!capabilities?.length) return <p className="text-gray-500">No capabilities extracted.</p>

  // Group by category
  const grouped = {}
  for (const cap of capabilities) {
    const cat = cap.category || 'Other'
    if (!grouped[cat]) grouped[cat] = []
    grouped[cat].push(cap)
  }

  return (
    <div className="space-y-6">
      {Object.entries(grouped).map(([category, caps]) => (
        <div key={category}>
          <h3 className="text-lg font-semibold text-gray-800 mb-3">{category}</h3>
          <div className="space-y-3">
            {caps.map((cap, i) => (
              <div key={i} className="border border-gray-100 rounded-lg p-4 hover:bg-gray-50">
                <div className="flex items-start justify-between">
                  <h4 className="font-medium text-gray-900">{cap.name}</h4>
                  <span className={`text-xs px-2 py-1 rounded-full ${
                    cap.evidence === 'shown' ? 'bg-green-100 text-green-700' :
                    cap.evidence === 'both' ? 'bg-blue-100 text-blue-700' :
                    'bg-yellow-100 text-yellow-700'
                  }`}>
                    {cap.evidence}
                  </span>
                </div>
                <p className="text-sm text-gray-600 mt-1">{cap.description}</p>
                {cap.business_value && (
                  <p className="text-sm text-gray-500 mt-2 italic">{cap.business_value}</p>
                )}
                {cap.related_use_case && (
                  <span className="inline-block mt-2 text-xs bg-gray-100 text-gray-600 px-2 py-1 rounded">
                    {cap.related_use_case}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}


function PersonasTab({ personas }) {
  if (!personas?.length) return <p className="text-gray-500">No personas identified.</p>

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      {personas.map((persona, i) => (
        <div key={i} className="border border-gray-200 rounded-xl p-6">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center">
              <span className="text-blue-700 font-bold text-sm">
                {persona.role?.charAt(0)?.toUpperCase() || '?'}
              </span>
            </div>
            <div>
              <h3 className="font-semibold text-gray-900">{persona.role}</h3>
              <span className="text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded-full">
                {persona.type}
              </span>
            </div>
          </div>

          {persona.goals?.length > 0 && (
            <div className="mb-3">
              <h4 className="text-sm font-medium text-gray-700 mb-1">Goals</h4>
              <ul className="text-sm text-gray-600 list-disc ml-4">
                {persona.goals.map((g, j) => <li key={j}>{g}</li>)}
              </ul>
            </div>
          )}

          {persona.pain_points_addressed?.length > 0 && (
            <div className="mb-3">
              <h4 className="text-sm font-medium text-gray-700 mb-1">Pain Points Addressed</h4>
              <ul className="text-sm text-gray-600 list-disc ml-4">
                {persona.pain_points_addressed.map((p, j) => <li key={j}>{p}</li>)}
              </ul>
            </div>
          )}

          {persona.screens_used?.length > 0 && (
            <div className="mb-3">
              <h4 className="text-sm font-medium text-gray-700 mb-1">Screens Used</h4>
              <div className="flex flex-wrap gap-1">
                {persona.screens_used.map((s, j) => (
                  <span key={j} className="text-xs bg-gray-100 text-gray-600 px-2 py-1 rounded">
                    {s}
                  </span>
                ))}
              </div>
            </div>
          )}

          {persona.key_interactions?.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-700 mb-1">Key Interactions</h4>
              <ul className="text-sm text-gray-600 list-disc ml-4">
                {persona.key_interactions.map((k, j) => <li key={j}>{k}</li>)}
              </ul>
            </div>
          )}
        </div>
      ))}
    </div>
  )
}
