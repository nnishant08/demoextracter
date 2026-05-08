import { useState, useCallback } from 'react'
import SearchForm from './components/SearchForm'
import VideoResults from './components/VideoResults'
import AnalysisProgress from './components/AnalysisProgress'
import ResultsView from './components/ResultsView'

// Views: search → videos → analyzing → results
const VIEWS = { SEARCH: 'search', VIDEOS: 'videos', ANALYZING: 'analyzing', RESULTS: 'results' }

export default function App() {
  const [view, setView] = useState(VIEWS.SEARCH)
  const [videos, setVideos] = useState([])
  const [query, setQuery] = useState('')
  const [selectedVideo, setSelectedVideo] = useState(null)
  const [jobId, setJobId] = useState(null)
  const [results, setResults] = useState(null)
  const [error, setError] = useState(null)

  const handleSearchResults = (videoList, searchQuery) => {
    setVideos(videoList)
    setQuery(searchQuery)
    setView(VIEWS.VIDEOS)
    setError(null)
  }

  const handleSelectVideo = async (video) => {
    setSelectedVideo(video)
    setError(null)

    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: video.url }),
      })

      if (!res.ok) {
        const data = await res.json()
        throw new Error(data.detail || 'Failed to start analysis')
      }

      const data = await res.json()
      setJobId(data.job_id)
      setView(VIEWS.ANALYZING)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleAnalysisComplete = useCallback(async (completedJobId) => {
    try {
      const res = await fetch(`/api/results/${completedJobId}`)
      if (!res.ok) {
        const data = await res.json()
        throw new Error(data.detail || 'Failed to fetch results')
      }
      const data = await res.json()
      setResults(data)
      setView(VIEWS.RESULTS)
    } catch (err) {
      setError(err.message)
      setView(VIEWS.SEARCH)
    }
  }, [])

  const handleAnalysisError = useCallback((errorMsg) => {
    setError(errorMsg)
    setView(VIEWS.VIDEOS)
  }, [])

  const handleNewSearch = () => {
    setView(VIEWS.SEARCH)
    setVideos([])
    setQuery('')
    setSelectedVideo(null)
    setJobId(null)
    setResults(null)
    setError(null)
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Minimal header */}
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <button onClick={handleNewSearch} className="text-lg font-bold text-gray-900 hover:text-blue-600 transition-colors">
            Demo Intel
          </button>
          {view !== VIEWS.SEARCH && (
            <button
              onClick={handleNewSearch}
              className="text-sm text-gray-500 hover:text-gray-700"
            >
              Start Over
            </button>
          )}
        </div>
      </header>

      {/* Error banner */}
      {error && (
        <div className="max-w-6xl mx-auto px-6 mt-4">
          <div className="p-4 bg-red-50 border border-red-200 rounded-lg flex items-start justify-between">
            <p className="text-red-700 text-sm">{error}</p>
            <button onClick={() => setError(null)} className="text-red-400 hover:text-red-600 ml-4">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>
      )}

      {/* Main content */}
      <main className="max-w-6xl mx-auto px-6 py-10">
        {view === VIEWS.SEARCH && (
          <SearchForm onResults={handleSearchResults} />
        )}

        {view === VIEWS.VIDEOS && (
          <VideoResults
            videos={videos}
            query={query}
            onSelect={handleSelectVideo}
            onBack={handleNewSearch}
          />
        )}

        {view === VIEWS.ANALYZING && (
          <AnalysisProgress
            jobId={jobId}
            video={selectedVideo}
            onComplete={handleAnalysisComplete}
            onError={handleAnalysisError}
          />
        )}

        {view === VIEWS.RESULTS && (
          <ResultsView
            results={results}
            onNewSearch={handleNewSearch}
          />
        )}
      </main>
    </div>
  )
}
