export default function VideoResults({ videos, query, onSelect, onBack }) {
  if (!videos.length) {
    return (
      <div className="max-w-4xl mx-auto text-center py-12">
        <p className="text-gray-500 text-lg mb-4">No demo videos found for "{query}"</p>
        <button
          onClick={onBack}
          className="text-blue-600 hover:text-blue-700 font-medium"
        >
          Try a different search
        </button>
      </div>
    )
  }

  return (
    <div className="max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Select a Demo</h2>
          <p className="text-gray-500 mt-1">
            Found {videos.length} results for "{query}"
          </p>
        </div>
        <button
          onClick={onBack}
          className="text-sm text-gray-500 hover:text-gray-700 font-medium"
        >
          New Search
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {videos.map((video, i) => (
          <button
            key={video.video_id || i}
            onClick={() => onSelect(video)}
            className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden hover:shadow-md hover:border-blue-300 transition-all text-left group"
          >
            <div className="relative">
              <img
                src={video.thumbnail}
                alt={video.title}
                className="w-full h-48 object-cover bg-gray-100"
                onError={(e) => {
                  e.target.src = `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180" fill="%23e5e7eb"><rect width="320" height="180"/><text x="160" y="90" text-anchor="middle" fill="%239ca3af" font-size="14">No thumbnail</text></svg>')}`
                }}
              />
              <span className="absolute bottom-2 right-2 bg-black/80 text-white text-xs px-2 py-1 rounded">
                {video.duration_formatted}
              </span>
            </div>
            <div className="p-4">
              <h3 className="font-medium text-gray-900 line-clamp-2 group-hover:text-blue-600 transition-colors">
                {video.title}
              </h3>
              <div className="flex items-center gap-3 mt-2 text-sm text-gray-500">
                <span>{video.channel}</span>
                {video.view_count > 0 && (
                  <span>{formatViews(video.view_count)} views</span>
                )}
              </div>
            </div>
          </button>
        ))}
      </div>
    </div>
  )
}

function formatViews(count) {
  if (count >= 1_000_000) return `${(count / 1_000_000).toFixed(1)}M`
  if (count >= 1_000) return `${(count / 1_000).toFixed(1)}K`
  return count.toString()
}
