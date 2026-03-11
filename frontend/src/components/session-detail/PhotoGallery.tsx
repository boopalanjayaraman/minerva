import { useState, useEffect } from 'react'
import { Dialog, DialogContent, DialogClose } from '@/components/ui/dialog'
import SafeIcon from '@/components/common/SafeIcon'
import type { Attachment } from '@/types/session'
interface Props { attachments: Attachment[] }
export default function PhotoGallery({ attachments }: Props) {
  const [selected, setSelected] = useState<number | null>(null)
  const handleKey = (e: KeyboardEvent) => {
    if (selected === null) return
    if (e.key === 'ArrowLeft') setSelected((selected - 1 + attachments.length) % attachments.length)
    if (e.key === 'ArrowRight') setSelected((selected + 1) % attachments.length)
    if (e.key === 'Escape') setSelected(null)
  }
  useEffect(() => { if (selected !== null) { window.addEventListener('keydown', handleKey); return () => window.removeEventListener('keydown', handleKey) } }, [selected])
  const formatTs = (ts: string) => { try { return new Date(ts).toLocaleString() } catch { return ts } }
  return (
    <>
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
        {attachments.map((a, i) => (
          <button key={a.attachment_id} onClick={() => setSelected(i)} className="relative group overflow-hidden rounded-lg border border-border hover:border-primary transition-colors" aria-label={`View photo ${i + 1}`}>
            <img src={a.gcs_url} alt={`Attachment ${i + 1}`} className="w-full h-40 object-cover group-hover:scale-105 transition-transform duration-300" />
            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/20 transition-colors flex items-center justify-center">
              <SafeIcon name="ZoomIn" size={24} color="white" className="opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
            <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/60 to-transparent p-2">
              <p className="text-xs text-white/70">{formatTs(a.captured_at)}</p>
            </div>
          </button>
        ))}
      </div>
      <Dialog open={selected !== null} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent className="max-w-4xl w-full p-0 bg-black border-0">
          {selected !== null && (
            <div className="relative w-full h-screen md:h-auto md:max-h-[80vh] flex items-center justify-center">
              <img src={attachments[selected].gcs_url} alt="" className="w-full h-full object-contain" />
              <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/80 to-transparent p-4">
                <p className="text-white/50 text-xs">{selected + 1} of {attachments.length}</p>
              </div>
              {attachments.length > 1 && (
                <>
                  <button onClick={() => setSelected((selected - 1 + attachments.length) % attachments.length)} className="absolute left-4 top-1/2 -translate-y-1/2 z-10 p-2 rounded-full bg-white/20 hover:bg-white/30 transition-colors" aria-label="Previous">
                    <SafeIcon name="ChevronLeft" size={24} color="white" />
                  </button>
                  <button onClick={() => setSelected((selected + 1) % attachments.length)} className="absolute right-4 top-1/2 -translate-y-1/2 z-10 p-2 rounded-full bg-white/20 hover:bg-white/30 transition-colors" aria-label="Next">
                    <SafeIcon name="ChevronRight" size={24} color="white" />
                  </button>
                </>
              )}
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
