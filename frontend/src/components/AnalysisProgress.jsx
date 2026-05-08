import { useEffect, useState } from 'react'

const STEPS = [
  { key: 'ingestion', label: 'Video Ingestion', desc: 'Downloading video and extracting frames' },
  { key: 'transcription', label: 'Transcription', desc: 'Converting audio to text' },
  { key: 'assembly', label: 'Scene Assembly', desc: 'Pairing frames with narration' },
  { key: 'analysis', label: 'Scene Analysis', desc: 'Analyzing each scene with AI' },
  { key: 'synthesis', label: 'Synthesis', desc: 'Generating final report' },
]

export default function AnalysisProgress({ jobId, video, onComplete, onError }) {
  const [status, setStatus] = useState({
    step: 'queued',
    step_number: 0,
    detail: 'Starting analysis...',
    scene_progress: null,
  })

  useEffect(() => {
    const eventSource = new EventSource(`/api/status/${jobId}`)

    eventSource.onmessage = (event) => {
      const data = JSON.parse(event.data)
      setStatus(data)

      if (data.status === 'complete') {
        eventSource.close()
        onComplete(jobId)
      } else if (data.status === 'error') {
        eventSource.close()
        onError(data.error)
      }
    }

    eventSource.onerror = () => {
      eventSource.close()
      onError('Connection to server lost')
    }

    return () => eventSource.close()
  }, [jobId, onComplete, onError])

  const currentStepIndex = STEPS.findIndex(s => s.key === status.step)

  return (
    <div className="max-w-3xl mx-auto">
      <div className="text-center mb-8">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">Analyzing Demo</h2>
        <p className="text-gray-500 line-clamp-1">{video?.title}</p>
      </div>

      {/* Step progress */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-8">
        <div className="space-y-4">
          {STEPS.map((step, i) => {
            const isActive = step.key === status.step
            const isComplete = i < currentStepIndex || status.status === 'complete'
            const isPending = i > currentStepIndex && status.status !== 'complete'

            return (
              <div key={step.key} className="flex items-start gap-4">
                {/* Step indicator */}
                <div className="flex-shrink-0 mt-0.5">
                  {isComplete ? (
                    <div className="w-7 h-7 rounded-full bg-green-500 flex items-center justify-center">
                      <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                      </svg>
                    </div>
                  ) : isActive ? (
                    <div className="w-7 h-7 rounded-full bg-blue-500 flex items-center justify-center">
                      <svg className="animate-spin h-4 w-4 text-white" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                      </svg>
                    </div>
                  ) : (
                    <div className="w-7 h-7 rounded-full bg-gray-200 flex items-center justify-center">
                      <span className="text-xs font-medium text-gray-500">{i + 1}</span>
                    </div>
                  )}
                </div>

                {/* Step content */}
                <div className="flex-1 min-w-0">
                  <div className={`font-medium ${isActive ? 'text-blue-700' : isComplete ? 'text-green-700' : 'text-gray-400'}`}>
                    {step.label}
                  </div>
                  {isActive && (
                    <div className="mt-1">
                      <p className="text-sm text-gray-500">{status.detail}</p>
                      {status.scene_progress && step.key === 'analysis' && (
                        <div className="mt-2">
                          <div className="flex items-center justify-between text-xs text-gray-500 mb-1">
                            <span>Scene {status.scene_progress.current} of {status.scene_progress.total}</span>
                            <span>{Math.round((status.scene_progress.current / status.scene_progress.total) * 100)}%</span>
                          </div>
                          <div className="w-full bg-gray-200 rounded-full h-2">
                            <div
                              className="bg-blue-500 h-2 rounded-full transition-all duration-500"
                              style={{ width: `${(status.scene_progress.current / status.scene_progress.total) * 100}%` }}
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                  {isComplete && !isActive && (
                    <p className="text-sm text-green-600 mt-0.5">Complete</p>
                  )}
                  {isPending && (
                    <p className="text-sm text-gray-400 mt-0.5">{step.desc}</p>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
