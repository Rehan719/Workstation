import React, { useEffect } from 'react'
import { Command } from 'cmdk'
import { Search, Clock, Lock } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useIdentity } from '../../lib/useIdentity'
import { NAV_BY_ID, OPEN_PALETTE_EVENT, heldSentence, inPalette, opensFor, paletteFor, type NavEntry } from '../../lib/navRegistry'
import { forgetOtherSignIns, readRecents, rememberOpened } from '../../lib/recents'
import { Dialog } from '../ui/Dialog'   // W2405 (merged round D03, P11.9) - the native dialog: focus kept inside, given back

// W2407 (merged round D05, P11.13) - THE PALETTE OPENS PAGES, AND NOTHING ELSE. Ctrl/Cmd+K (or the sidebar's "Find a
// page") opens it. It lists what the navigation registry (lib/navRegistry.ts) holds and nothing typed here: every page
// the signed-in account may open, by the sidebar's sections, with roles and holds applied exactly as the sidebar applies
// them (opensFor); this sign-in's recent pages (lib/recents.ts: page ids only, only once the person chose to keep them, per sign-in, cleared at sign-out); and,
// apart, the pages its role admits that are held for it or not built yet, each with its sentence (a held page opens and
// says its hold; a page not built opens too, and its own page says what is not built (review 1: the page audit moved it
// to the finder, so the finder must open it); only an address that shows no page of its own, Entity Control's redirect,
// is not offered to open). Typing filters by the pages' labels alone: no record is
// searched or held in the browser. Enter or a click opens the page; the arrow keys move; Escape closes it and returns
// focus to where it was. It reads the session only while it is open (lib/useIdentity.ts), and asks for nothing else.
// W2405 (merged round D03, P11.9): it is the shared Dialog (components/ui/Dialog.tsx, a native <dialog>): Tab stays
// inside it, Escape and its close control close it, and the Dialog gives focus back to the element that had it.
// It was 12 destinations typed here, /admin among them for everyone (W574 corrected one that led nowhere).

const SECTION = 'text-[10px] font-black uppercase text-slate-500 tracking-[0.2em] mt-4 mb-2 px-2'

//  the label alone is searched (cmdk's value is the row's own key, so its id and address are never matched)
export const byLabel = (_value: string, search: string, keywords?: string[]): number =>
  (keywords?.[0] ?? '').toLowerCase().includes(search.trim().toLowerCase()) ? 1 : 0

export interface CommandPaletteProps {
  open: boolean
  setOpen: React.Dispatch<React.SetStateAction<boolean>>
  setActiveTab: (id: string) => void
}

export const CommandPalette = ({ open, setOpen, setActiveTab }: CommandPaletteProps) => {
  const navigate = useNavigate()

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === 'k' && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        setOpen((open: boolean) => !open)
      }
    }
    const ask = () => { setOpen(true) }
    //  a change of who is signed in, in this tab or another (any change of this browser's storage is asked about:
    //  the asking is cheap and removes only other sign-ins' recents): the last sign-in's recents go
    const who = () => forgetOtherSignIns()
    readRecents()   // G185 (FU-3513) - a list kept before it was a choice is removed at once
    document.addEventListener('keydown', down)
    window.addEventListener(OPEN_PALETTE_EVENT, ask)
    window.addEventListener('ws:identity', who)
    window.addEventListener('storage', who)
    return () => {
      document.removeEventListener('keydown', down)
      window.removeEventListener(OPEN_PALETTE_EVENT, ask)
      window.removeEventListener('ws:identity', who)
      window.removeEventListener('storage', who)
    }
  }, [])

  const go = (e: NavEntry) => {
    setActiveTab(e.id)
    rememberOpened(e.id)
    navigate(e.path)
    setOpen(false)
  }

  return (
    //  review 1 of D03: the palette is a light menu (it holds a filter of page names, nothing a stray click could lose),
    //  so a click on its shade closes it, as it did before the round; a plain 'dialog' keeps its draft
    <Dialog open={open} onClose={() => setOpen(false)} title="Find a page" hideTitle variant="dialog" dismissOnShade
      panelClassName="w-full max-w-2xl bg-surface border border-subtle rounded-3xl shadow-2xl glass-card">
      <Pages go={go} />
    </Dialog>
  )
}

const Pages = ({ go }: { go: (e: NavEntry) => void }) => {
  const identity = useIdentity()
  const { sections, held } = paletteFor(identity)
  //  this sign-in's recents, each only while it opens for the account now
  const recent = readRecents().map(id => NAV_BY_ID[id]).filter(e => e && inPalette(e) && opensFor(identity, e))
  return (
    <Command className="p-4" label="Find a page" filter={byLabel} loop>
      <div className="flex items-center gap-3 border-b border-white/5 pb-4 mb-4">
        <Search className="text-aura" size={20} />
        <Command.Input
          autoFocus
          aria-label="Find a page by its name"
          placeholder="Find a page by its name..."
          className="flex-1 bg-transparent border-none outline-none text-lg font-bold placeholder-slate-600"
        />
      </div>
      <Command.List className="max-h-[300px] overflow-y-auto custom-scrollbar space-y-2">
        <Command.Empty className="p-4 text-center text-slate-500 font-bold">No page has that name.</Command.Empty>
        {recent.length > 0 && (
          <Command.Group heading="Recent" className={SECTION}>
            {recent.map(e => <Item key={`recent:${e.id}`} row={`recent:${e.id}`} entry={e} icon={Clock} onSelect={() => go(e)} />)}
          </Command.Group>
        )}
        {sections.map(({ group, entries }) => (
          <Command.Group key={group.id} heading={`Pages: ${group.label}`} className={SECTION}>
            {entries.map(e => <Item key={e.id} row={`page:${e.id}`} entry={e} icon={e.icon} onSelect={() => go(e)} />)}
          </Command.Group>
        ))}
        {held.length > 0 && (
          <Command.Group heading="Held or not built yet" className={SECTION}>
            {held.map(e => (
              <Item key={`held:${e.id}`} row={`held:${e.id}`} entry={e} icon={Lock} said={heldSentence(e)}
                disabled={e.kind !== 'page'} onSelect={() => go(e)} />
            ))}
          </Command.Group>
        )}
      </Command.List>
    </Command>
  )
}

const Item = ({ row, entry, icon: Icon, onSelect, said, disabled }:
  { row: string; entry: NavEntry; icon: React.ElementType; onSelect: () => void; said?: string; disabled?: boolean }) => (
  <Command.Item
    value={row}
    keywords={[entry.label]}
    disabled={disabled}
    onSelect={onSelect}
    data-nav-row={row}
    className="flex items-center gap-4 px-4 py-3 rounded-xl cursor-pointer aria-selected:bg-aura/10 hover:bg-aura/10 transition-colors group aria-disabled:cursor-default"
  >
    <div className="p-2 bg-white/5 rounded-lg group-hover:text-aura">
      <Icon size={18} />
    </div>
    <div className="min-w-0">
      <span className="font-bold text-sm text-ink-secondary">{entry.label}</span>
      {said && <p className="text-[11px] text-slate-400 font-medium normal-case tracking-normal">{said}</p>}
    </div>
  </Command.Item>
)
