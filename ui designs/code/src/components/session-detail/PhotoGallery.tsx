
'use client'

import { useState, useEffect } from 'react'
import { Dialog, DialogContent, DialogClose } from '@/components/ui/dialog'
import SafeIcon from '@/components/common/SafeIcon'
import type { Attachment } from '@/data/session'

interface PhotoGalleryProps {
  attachments: Attachment[]
  isClient: boolean
}

export default function PhotoGallery({ attachments, isClient }: PhotoGalleryProps) {
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null)
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
  }, [])

  const handlePrevious = () => {
    if (selectedIndex !== null) {
      setSelectedIndex((selectedIndex - 1 + attachments.length) % attachments.length)
    }
  }

  const handleNext = () => {
    if (selectedIndex !== null) {
      setSelectedIndex((selectedIndex + 1) % attachments.length)
    }
  }

  const handleKeyDown = (e: KeyboardEvent) => {
    if (selectedIndex === null) return
    if (e.key === 'ArrowLeft') handlePrevious()
    if (e.key === 'ArrowRight') handleNext()
    if (e.key === 'Escape') setSelectedIndex(null)
  }

  useEffect(() => {
    if (selectedIndex !== null) {
      window.addEventListener('keydown', handleKeyDown)
      return () => window.removeEventListener('keydown', handleKeyDown)
    }
  }, [selectedIndex, attachments.length])

  const isOpen = (isClient || mounted) && selectedIndex !== null

  return (
    <>
      {/* Thumbnail Grid */}
      <div className={`grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4 transition-opacity duration-300 ${isClient ? 'opacity-100' : 'opacity-95'}`}>
        {attachments.map((attachment, index) => (
          <button
            key={attachment.id}
            onClick={() => setSelectedIndex(index)}
            className="relative group overflow-hidden rounded-lg border border-border hover:border-primary transition-colors"
            aria-label={`View photo: ${attachment.description}`}
          >
            <img
              src={attachment.url}
              alt={attachment.description}
              className="w-full h-40 object-cover group-hover:scale-105 transition-transform duration-300"
            />
            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/20 transition-colors flex items-center justify-center">
              <SafeIcon
                name="ZoomIn"
                size={24}
                color="white"
                className="opacity-0 group-hover:opacity-100 transition-opacity"
              />
            </div>
            <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/60 to-transparent p-2">
              <p className="text-xs text-white font-medium truncate">
                {attachment.description}
              </p>
              <p className="text-xs text-white/70">{attachment.timestamp}</p>
            </div>
          </button>
        ))}
      </div>

      {/* Lightbox Modal */}
      <Dialog open={isOpen} onOpenChange={(open) => !open && setSelectedIndex(null)}>
        <DialogContent className="max-w-4xl w-full p-0 bg-black border-0">
          {selectedIndex !== null && (
            <div className="relative w-full h-screen md:h-auto md:max-h-[80vh] flex items-center justify-center">
              {/* Image */}
              <img
                src={attachments[selectedIndex].url}
                alt={attachments[selectedIndex].description}
                className="w-full h-full object-contain"
              />

              {/* Image Info */}
              <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/80 to-transparent p-4">
                <p className="text-white font-semibold">
                  {attachments[selectedIndex].description}
                </p>
                <p className="text-white/70 text-sm">
                  {attachments[selectedIndex].timestamp}
                </p>
                <p className="text-white/50 text-xs mt-1">
                  {selectedIndex + 1} of {attachments.length}
                </p>
              </div>

              {/* Navigation Buttons */}
              {attachments.length > 1 && (
                <>
                  <button
                    onClick={handlePrevious}
                    className="absolute left-4 top-1/2 -translate-y-1/2 z-10 p-2 rounded-full bg-white/20 hover:bg-white/30 transition-colors"
                    aria-label="Previous photo"
                  >
                    <SafeIcon name="ChevronLeft" size={24} color="white" />
                  </button>
                  <button
                    onClick={handleNext}
                    className="absolute right-4 top-1/2 -translate-y-1/2 z-10 p-2 rounded-full bg-white/20 hover:bg-white/30 transition-colors"
                    aria-label="Next photo"
                  >
                    <SafeIcon name="ChevronRight" size={24} color="white" />
                  </button>
                </>
              )}

              {/* Close Button */}
              <DialogClose className="absolute top-4 right-4 z-10 p-2 rounded-full bg-white/20 hover:bg-white/30 transition-colors">
                <SafeIcon name="X" size={24} color="white" />
              </DialogClose>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
