import React, { useState } from 'react'
import type { CampusZone } from '../lib/types'

interface CampusHeatmapProps {
  zones: CampusZone[]
  selectedZoneId?: string | null
  onSelectZone?: (zoneId: string) => void
}

export const CampusHeatmap: React.FC<CampusHeatmapProps> = ({
  zones,
  selectedZoneId,
  onSelectZone,
}) => {
  const [hovered, setHovered] = useState<CampusZone | null>(null)
  const maxActivity = Math.max(1, ...zones.map((z) => z.total_activity || 0))
  const byId = new Map(zones.map((z) => [z.id, z]))

  const getHeatColor = (activity: number) => {
    const ratio = activity / maxActivity
    if (ratio >= 0.75) return '#d97706'
    if (ratio >= 0.4) return '#f59e0b'
    if (ratio > 0) return '#fcd34d'
    return '#ddd9ce'
  }

  return (
    <div className="space-y-3">
      <div className="relative rounded-xl border border-casefile-200 bg-casefile-100 p-3">
        <svg
          viewBox="0 0 600 340"
          className="w-full h-64 rounded-lg bg-casefile-50 border border-casefile-200"
          role="img"
          aria-label="Campus Zone Activity Heatmap"
        >
          {/* Grid lines */}
          {[120, 240, 360, 480].map((x) => (
            <line key={x} x1={x} y1={0} x2={x} y2={340} stroke="#efede7" strokeWidth={1} />
          ))}
          {[85, 170, 255].map((y) => (
            <line key={y} x1={0} y1={y} x2={600} y2={y} stroke="#efede7" strokeWidth={1} />
          ))}

          {/* Adjacency edges */}
          {zones.map((z) =>
            (z.adjacent_zone_ids || []).map((adjId) => {
              const target = byId.get(adjId)
              if (!target || z.id > target.id) return null
              return (
                <line
                  key={`${z.id}-${target.id}`}
                  x1={z.x_norm * 520 + 40}
                  y1={z.y_norm * 260 + 40}
                  x2={target.x_norm * 520 + 40}
                  y2={target.y_norm * 260 + 40}
                  stroke="#c7c0b0"
                  strokeWidth={2}
                  strokeDasharray="4 4"
                />
              )
            })
          )}

          {/* Zone nodes */}
          {zones.map((z) => {
            const cx = z.x_norm * 520 + 40
            const cy = z.y_norm * 260 + 40
            const activity = z.total_activity || 0
            const radius = 16 + Math.min(18, activity * 4)
            const isSelected = selectedZoneId === z.id
            return (
              <g
                key={z.id}
                className="cursor-pointer"
                onMouseEnter={() => setHovered(z)}
                onMouseLeave={() => setHovered(null)}
                onClick={() => onSelectZone?.(z.id)}
              >
                <circle
                  cx={cx}
                  cy={cy}
                  r={radius + 8}
                  fill={getHeatColor(activity)}
                  fillOpacity={0.22}
                />
                <circle
                  cx={cx}
                  cy={cy}
                  r={radius}
                  fill={getHeatColor(activity)}
                  stroke={isSelected ? '#1c1917' : '#78350f'}
                  strokeWidth={isSelected ? 3 : 1.5}
                />
                <text
                  x={cx}
                  y={cy + 4}
                  textAnchor="middle"
                  className="fill-casefile-900 text-[11px] font-bold pointer-events-none"
                >
                  {z.code}
                </text>
                <text
                  x={cx}
                  y={cy + radius + 14}
                  textAnchor="middle"
                  className="fill-casefile-700 text-[11px] font-medium pointer-events-none"
                >
                  {z.name}
                </text>
              </g>
            )
          })}
        </svg>

        {hovered && (
          <div className="mt-2 flex flex-wrap items-center justify-between rounded-lg bg-white px-3 py-2 text-xs border border-casefile-200">
            <span className="font-semibold text-casefile-900">
              {hovered.name} ({hovered.code})
            </span>
            <span className="text-casefile-700">
              Lost: <strong>{hovered.lost_count ?? 0}</strong> · Found:{' '}
              <strong>{hovered.found_count ?? 0}</strong>
            </span>
          </div>
        )}
      </div>
    </div>
  )
}
