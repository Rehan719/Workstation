import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import React, { useState, useEffect, useMemo } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold
import axios from 'axios';
import {
  Search, Package, Loader2, AlertTriangle,
  Crown, Boxes, Layers, Globe2, ExternalLink, ArrowDownAZ, X,
} from 'lucide-react';
import { Card, Badge } from '@workstation/ui';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import { apiJson, errorMessage, provenanceBadge, complianceChip } from '../../lib/api';
import { AskPerson } from '../../components/AskPerson';   // W968 (P5.14 clause 6)

// ── Types ─────────────────────────────────────────────────────────────────────
//
// The Living Marketplace is the §12 economy surface. Two distinct layers:
//
//   1. CATALOGUE (/api/v1/catalog/products) — the platform's LIVE registered products. Every entry
//      is a real, openable capability.
//   2. LISTINGS (/api/v1/marketplace/listings) — what someone has actually PRICED for virtual-WST
//      trade. Purchases run through the real token ledger and return a real receipt.
//
// W392 — an earlier round left layer 2 unwired, noting the listings economy was Owner-gated and
// must not be "seeded with invented sales/trust figures". That was the right call at the time: the
// backend was auto-writing six fabricated listings at boot (invented products, invented prices,
// certified: true asserted by nobody). The Owner has since decided to wire it ON REAL DATA, so the
// fabricated seeds were retired and listings now derive from the real catalogue — unpriced and
// uncertified, because nobody has priced or certified them. Money here stays virtual WST; no
// real-money rail is involved.

interface CatalogProduct {
  slug: string;
  name: string;
  tier: string;
  category: string;
  features: string[];
  // W496 (FU-114) — a LIVE card listed features nothing serves; the declared-and-not-built ones are
  // named as that, with the basis in the tooltip
  features_declared_not_built?: string[];
  features_basis?: string;
  source: string | null;
  route: string | null;
  status?: 'live' | 'source' | 'legacy';   // W470 — live: a served surface; source: a pointer, nothing served; legacy: an archived directory
  live?: boolean;
  has_directory?: boolean;   // W782 (FU-888)
}

// W392 — the TRADEABLE layer. The catalogue above says what exists; a listing says what someone has
// priced for virtual-WST trade.
// W491 (sweep S12.8, C10) — this comment, and the caption below it, described a filtering that does
// not happen: W444 stopped hiding unpriced listings (hiding them made the grid look empty), so EVERY
// listing renders and the catalogue-derived ones are badged 'unpriced — not for sale'. The empty state
// three hundred lines down already said so correctly, and contradicted this.
interface Listing {
  id: string;
  name: string;
  description: string;
  author: string;
  category: string;
  price_wst: number;
  //  P3.7 (W586) — whether a price was SET, from the record. Optional, because a listing written before
  //  this round has no such field and the `price_wst > 0` fallback below is what tells the truth about it.
  priced?: boolean;
  price_basis?: string;
  //  W1787 (P5.2) — a listing made from an entity's deliverable: its price is read by the server on every read from the
  //  deliverable's declared cost (price_read), never typed; price_says is the server's own short sentence for it.
  price_read?: { from: string; rule: string; price_wst: number | null };
  price_says?: string;
  source_deliverable_id?: string;
  tier: string;
  certified: boolean;
  status: string;
  sales_count: number;
  origin: string;
  route: string;
}

const CATEGORY_ICON: Record<string, React.ElementType> = {
  SDK: Boxes,
  Platform: Layers,
  Domain: Globe2,
};

const normalizeCategory = (cat: string) => cat.split(' (')[0].trim();

const TIER_RANK: Record<string, number> = {
  'Enterprise+': 0, 'Enterprise': 1, 'Standard/Pro/Enterprise': 2, 'Standard/Pro': 3, 'Domain': 4,
};
const tierRank = (t: string) => TIER_RANK[t] ?? 5;
type SortMode = 'name' | 'tier';

// ── Component ─────────────────────────────────────────────────────────────────

export const LivingMarketplace: React.FC = () => {
  const navigate = useNavigate();

  const [catalogProducts, setCatalogProducts] = useState<CatalogProduct[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  //  W1040 - the catalogue's failure, by what it was: one fixed sentence was said for every failure
  const [catalogError, setCatalogError] = useState('');
  const [productSearch, setProductSearch] = useState('');
  const [activeCategory, setActiveCategory] = useState<string | null>(null);
  const [sortMode, setSortMode] = useState<SortMode>('tier');

  const [listings, setListings] = useState<Listing[]>([]);
  const [listingsError, setListingsError] = useState('');
  //  W1040 - a failed read of the listings, held apart from a failed purchase: the list beneath its notice said none
  //  were registered when nothing had been read
  const [listingsUnread, setListingsUnread] = useState('');
  const [buying, setBuying] = useState<string | null>(null);
  const [receipt, setReceipt] = useState<string>('');

  useEffect(() => {
    axios.get('/api/v1/catalog/products')
      .then(r => setCatalogProducts(r.data.products))
      .catch(e => setCatalogError(errorMessage(e)))
      .finally(() => setCatalogLoading(false));
  }, []);

  const loadListings = () => {
    apiJson<Listing[]>('/api/v1/marketplace/listings')
      .then(d => { setListings(Array.isArray(d) ? d : []); setListingsUnread(''); })
      .catch(e => setListingsUnread(`The listings could not be read: ${errorMessage(e)}`));
  };
  useEffect(loadListings, []);

  // Only what someone has actually priced is purchasable. A §11-held listing never reaches the
  // client — the backend filters it — so nothing here can offer a compliance-failed item.
  //  P3.7 (W586) — ONE reading of "is this priced", used everywhere below. It prefers the record's own
  //  statement and falls back to the number for listings written before that field existed; both say the
  //  same thing, and the fallback is not removed because it is true of those listings.
  const isPriced = (l: { priced?: boolean; price_wst: number }) =>
    (typeof l.priced === 'boolean' ? l.priced : l.price_wst > 0);
  const tradeable = listings.filter(l => isPriced(l) && l.status !== 'held');
  // W444 — unpriced listings were hidden entirely, so the PATCH that could ever price one had
  // no possible surface and the §12 tradeable economy was structurally empty forever. All
  // listings render now; unpriced ones are badged, and the detail drawer hosts edit/delete.
  const [drawerId, setDrawerId] = useState<string | null>(null);

  const purchase = async (l: Listing) => {
    setBuying(l.id);
    setListingsError('');
    setReceipt('');
    try {
      // Field names taken from a real response, not assumed: the server returns receipt_id,
      // listing_name, quantity, total_cost_wst and status.
      const res = await apiJson<{
        receipt_id?: string; listing_name?: string; quantity?: number;
        total_cost_wst?: number; status?: string;
      }>(`/api/v1/marketplace/listings/${l.id}/purchase`, { method: 'POST', body: { quantity: 1 } });
      const cost = res.total_cost_wst ?? l.price_wst;
      setReceipt(
        `${res.status === 'confirmed' ? 'Confirmed' : res.status ?? 'Recorded'}: ` +
        `${res.quantity ?? 1} × "${res.listing_name ?? l.name}" for ${cost.toLocaleString()} WST (virtual).` +
        (res.receipt_id ? ` Receipt ${res.receipt_id}.` : ''),
      );
      loadListings();
    } catch (e) {
      // 409 sold-out and 409 §11-held are real outcomes, not glitches — show what the server said.
      setListingsError(errorMessage(e));
    } finally {
      setBuying(null);
    }
  };

  // ── Derived ──────────────────────────────────────────────────────────────────

  const categories = useMemo(
    () => Array.from(new Set(catalogProducts.map(p => normalizeCategory(p.category)))).sort(),
    [catalogProducts]
  );

  const sortProducts = (list: CatalogProduct[]) =>
    [...list].sort(
      sortMode === 'name'
        ? (a, b) => a.name.localeCompare(b.name)
        : (a, b) => tierRank(a.tier) - tierRank(b.tier) || a.name.localeCompare(b.name)
    );

  const filteredCatalog = sortProducts(catalogProducts.filter(p =>
    (!activeCategory || normalizeCategory(p.category) === activeCategory) &&
    (!productSearch || p.name.toLowerCase().includes(productSearch.toLowerCase()) || p.slug.toLowerCase().includes(productSearch.toLowerCase()))
  ));

  const catalogSections = useMemo(() => {
    if (activeCategory) return [{ category: activeCategory, items: filteredCatalog }];
    const map = new Map<string, CatalogProduct[]>();
    filteredCatalog.forEach(p => { const k = normalizeCategory(p.category); map.set(k, [...(map.get(k) || []), p]); });
    return categories.filter(c => map.has(c)).map(c => ({ category: c, items: map.get(c)! }));
  }, [filteredCatalog, activeCategory, categories]);

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-8 pb-10">

      <header>
        <h1 className="text-3xl @[440px]:text-4xl @[900px]:text-5xl font-black mb-1 text-ink tracking-tighter uppercase italic break-words">
          Living <span className="text-accent">Marketplace</span>
        </h1>
        <p className="text-accent font-black uppercase text-xs tracking-[0.3em]">
          Sovereign Economy · {catalogProducts.filter(p => p.live).length} live products · {catalogProducts.length} registered entries ({catalogProducts.filter(p => p.has_directory).length} with a directory)
        </p>
        <p className="text-ink-muted text-xs font-semibold mt-3 max-w-2xl leading-relaxed">
          The platform's registered product directories. Only an entry marked live opens to a served surface on
          Workstation's own native AI fabric; a source entry is a pointer to code nothing serves yet, and a legacy
          entry is an archived directory that was never a product. Listings say which is which.
        </p>
      </header>

      {/* Controls */}
      <div className="flex flex-col gap-3">
        <div className="flex flex-col @[500px]:flex-row gap-3 @[500px]:items-center @[500px]:justify-between">
          <div className="flex items-center gap-3 px-4 py-2.5 bg-surface border border-subtle rounded-2xl max-w-xs flex-1">
            <Search size={14} className="text-ink-muted shrink-0" />
            <input
              value={productSearch}
              onChange={e => setProductSearch(e.target.value)}
              placeholder="Search products..."
              aria-label="Search products"
              className="bg-transparent outline-none text-xs text-ink font-bold w-full"
            />
            {productSearch && (
              <button type="button" onClick={() => setProductSearch('')} aria-label="Clear search" title="Clear" className="text-ink-muted hover:text-ink shrink-0">
                <X size={12} />
              </button>
            )}
          </div>
          <div className="flex items-center gap-1 p-1 rounded-xl bg-surface border border-subtle w-fit">
            {(['tier', 'name'] as SortMode[]).map(mode => (
              <button
                key={mode}
                type="button"
                onClick={() => setSortMode(mode)}
                {...({ 'aria-pressed': sortMode === mode ? 'true' : 'false' } as { 'aria-pressed': 'true' | 'false' })}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  sortMode === mode ? 'bg-accent text-accent-ink' : 'text-ink-muted hover:text-ink'
                }`}
              >
                {mode === 'tier' ? <Crown size={10} /> : <ArrowDownAZ size={10} />}
                {mode === 'tier' ? 'Tier' : 'Name'}
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => setActiveCategory(null)}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all ${
              activeCategory === null ? 'bg-accent text-accent-ink' : 'bg-surface text-ink-muted hover:text-ink border border-subtle'
            }`}>
            All ({catalogProducts.length})
          </button>
          {categories.map(cat => {
            const Icon = CATEGORY_ICON[cat] || Package;
            return (
              <button key={cat} type="button" onClick={() => setActiveCategory(cat)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold transition-all ${
                  activeCategory === cat ? 'bg-accent text-accent-ink' : 'bg-surface text-ink-muted hover:text-ink border border-subtle'
                }`}>
                <Icon size={11} /> {cat} ({catalogProducts.filter(p => normalizeCategory(p.category) === cat).length})
              </button>
            );
          })}
        </div>
      </div>

      {catalogLoading && (
        <div className="flex items-center justify-center py-20 gap-3 text-ink-muted">
          <Loader2 className="animate-spin" size={18} />
          <span className="text-xs font-black uppercase tracking-widest">Scanning Registry...</span>
        </div>
      )}
      {catalogError && (
        <div role="alert" data-testid="catalog-unread" className="flex items-center justify-center py-20 gap-3 text-danger">
          <AlertTriangle size={18} />
          <span className="text-xs font-black tracking-wide">The catalogue could not be read: {catalogError}</span>
        </div>
      )}

      {!catalogLoading && !catalogError && (
        <div className="space-y-12">
          {catalogSections.map(section => {
            const Icon = CATEGORY_ICON[section.category] || Package;
            return (
              <div key={section.category} className="space-y-5">
                {!activeCategory && (
                  <div className="flex items-center gap-3 pb-3 border-b border-slate-800/60">
                    <div className="p-2 rounded-xl bg-surface text-accent"><Icon size={14} /></div>
                    <h2 className="text-xs font-semibold text-ink">{section.category}</h2>
                    <span className="text-xs font-bold text-ink-muted">({section.items.length})</span>
                  </div>
                )}
                <div className="grid grid-cols-1 @[440px]:grid-cols-2 @[700px]:grid-cols-3 gap-5">
                  {section.items.map((product, i) => {
                    const PIcon = CATEGORY_ICON[normalizeCategory(product.category)] || Package;
                    const isPremium = product.tier === 'Enterprise+';
                    return (
                      <motion.div key={product.slug} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.02 }}>
                        <Card className={`relative h-full flex flex-col group transition-all p-6 ${isPremium ? 'border-accent-2/40 hover:border-accent-2/70 shadow-lg shadow-highlight/5' : 'hover:border-accent/50'}`}>
                          {isPremium && (
                            <div className="absolute -top-3 right-6 flex items-center gap-1 px-2.5 py-1 rounded-full bg-highlight text-accent-ink text-xs font-semibold shadow-lg">
                              <Crown size={9} /> Premium
                            </div>
                          )}
                          <div className="flex justify-between items-start mb-5">
                            <div className={`p-3 rounded-2xl transition-transform group-hover:scale-110 ${isPremium ? 'bg-accent-2/10 text-accent-2' : 'bg-surface-raised/50 text-accent'}`}>
                              <PIcon size={22} />
                            </div>
                            <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-overlay text-ink-muted border border-subtle text-right max-w-[110px] leading-tight">
                              {product.category}
                            </span>
                          </div>
                          <h3 className="text-base font-black mb-1 text-ink leading-tight">{product.name}</h3>
                          {product.status === 'legacy' && (
                            <p className="text-xs font-semibold text-warn mb-1" data-testid="catalog-legacy">Legacy archive — not a served product</p>
                          )}
                          {product.status === 'source' && (
                            <p className="text-xs font-semibold text-ink-muted mb-1" data-testid="catalog-source">Source pointer — nothing served yet</p>
                          )}
                          <p className="text-xs font-mono text-ink-muted uppercase mb-4 truncate">{product.slug}</p>
                          <div className="space-y-1.5 mb-5 flex-1">
                            {product.features.map(f => (
                              <div key={f} className="flex items-center gap-2 text-xs font-bold text-ink-muted">
                                <span className="w-1 h-1 rounded-full bg-accent shrink-0" />
                                {f}
                              </div>
                            ))}
                            {(product.features_declared_not_built || []).map(f => (
                              <div key={f} className="flex items-center gap-2 text-xs font-bold text-ink-muted"
                                   data-testid="catalog-not-built"
                                   title={product.features_basis || 'declared for this product and not built in this repository'}>
                                <span className="w-1 h-1 rounded-full bg-slate-700 shrink-0" />
                                <span className="line-through">{f}</span>
                                <span className="text-xs uppercase tracking-wider text-ink-muted">not built</span>
                              </div>
                            ))}
                          </div>
                          <div className="flex flex-wrap gap-2 items-center justify-between mt-auto pt-4 border-t border-slate-800/50">
                            <Badge variant="outline" className={`font-black text-xs ${isPremium ? 'border-accent-2/40 text-accent-2' : 'border-subtle text-ink-muted'}`}>
                              {product.tier}
                            </Badge>
                            {product.live && product.route && (
                              <button
                                type="button"
                                onClick={() => navigate(product.route!)}
                                className="flex items-center gap-1.5 px-3 py-1.5 bg-accent text-accent-ink font-black rounded-xl hover:scale-105 transition-all text-xs uppercase tracking-widest"
                              >
                                Open <ExternalLink size={10} />
                              </button>
                            )}
                          </div>
                        </Card>
                      </motion.div>
                    );
                  })}
                </div>
              </div>
            );
          })}
          {filteredCatalog.length === 0 && (
            <p className="text-xs text-ink-muted italic text-center py-12">No products match the current filters.</p>
          )}
        </div>
      )}

      {/* ── Tradeable listings (virtual WST) ──────────────────────────────────────
          Separate from the catalogue above on purpose: the catalogue says what EXISTS,
          this says what someone has PRICED. Nothing is presented as certified unless the
          listing actually carries a certification, and an empty state says why. */}
      <section className="border-t border-slate-800/60 pt-8">
        <h2 className="text-lg font-black uppercase tracking-tight text-ink italic">
          Listings <span className="text-accent">· virtual WST</span>
        </h2>
        <p className="text-ink-muted text-xs font-semibold mt-2 max-w-2xl leading-relaxed" data-testid="listings-caption">
          Priced for trade in virtual WST. Money here is simulated — no real-money rail is involved.
          Catalogue entries appear below as unpriced listings, badged <span className="text-ink-muted">unpriced — not
          for sale</span>; only a listing with a WST price can be bought.
        </p>

        {listingsUnread && (
          <div role="alert" data-testid="listings-unread" className="mt-4 flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2">
            <AlertTriangle size={12} className="text-danger shrink-0 mt-0.5" />
            <p className="text-xs font-bold text-danger leading-relaxed">{listingsUnread}</p>
          </div>
        )}
        {listingsError && (
          <div role="alert" className="mt-4 flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2">
            <AlertTriangle size={12} className="text-danger shrink-0 mt-0.5" />
            <p className="text-xs font-bold text-danger leading-relaxed">{listingsError}</p>
          </div>
        )}
        {receipt && (
          <div role="status" className="mt-4 rounded-xl border border-accent/30 bg-accent/10 px-3 py-2">
            <p className="text-xs font-bold text-accent leading-relaxed">{receipt}</p>
          </div>
        )}

        {/* W444 refuter lesson: the smoke needle must anchor on text that renders in EVERY
            state — this hint line is permanent, not conditional on what happens to be priced. */}
        {listings.length > 0 && (
          <p className="text-xs text-ink-muted font-bold mt-2">
            Open any listing to set its price (virtual WST), edit it, or get help setting the price.
            {' '}A listing that carries the Qur&apos;an&apos;s text takes no price. That check reads typed text only: it does not
            see a quotation under five words, a verse this platform holds no copy of, words mixed with others, or text inside a picture or a recording, so please keep
            those out of anything you price.
          </p>
        )}
        {listings.length === 0 ? (listingsUnread ? null : (
          <p className="text-xs text-ink-muted italic py-8">No listings are registered.</p>
        )) : (
          <>
            {/* W491 (refutation) - `tradeable` excludes BOTH unpriced and held listings, so this sentence
                described every registered listing as an unpriced catalogue entry; with a priced-but-held
                listing present the grid two lines below showed a WST price the sentence denied. Each
                reason is now counted separately, over the population it actually covers. */}
            {tradeable.length === 0 && (() => {
              const unpriced = listings.filter(l => !isPriced(l)).length;
              const held = listings.filter(l => isPriced(l) && l.status === 'held').length;
              return (
                <p className="text-xs text-ink-muted italic py-3" data-testid="listings-unpriced-count">
                  Nothing is offered for sale yet, of {listings.length} registered {listings.length === 1 ? 'listing' : 'listings'}:
                  {' '}{unpriced} {unpriced === 1 ? 'has' : 'have'} no WST price
                  {held > 0 ? `, and ${held} ${held === 1 ? 'is priced but held' : 'are priced but held'}` : ''}.
                </p>
              );
            })()}
            <div className="grid grid-cols-1 @[700px]:grid-cols-2 @[1100px]:grid-cols-3 gap-4 mt-5">
              {listings.map(l => (
                <Card key={l.id} className="p-4 flex flex-col gap-2 border-subtle cursor-pointer hover:border-subtle transition-colors"
                  onClick={() => setDrawerId(l.id)}>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <h3 className="text-sm font-black text-ink leading-tight">{l.name}</h3>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {l.certified && <Badge className="text-xs">Certified</Badge>}
                      {!isPriced(l) && <span data-testid="listing-unpriced" title={l.price_basis || 'no price was set on this listing'}
                        className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-muted">unpriced — not for sale</span>}
                    </div>
                  </div>
                  <p className="text-xs text-ink-muted font-semibold leading-relaxed line-clamp-3">{l.description}</p>
                  {l.price_read && l.price_says && (
                    <p data-testid="listing-price-read" title={l.price_read.rule}
                      className="text-xs text-ink-muted leading-relaxed"><HoldMark id="H38" />{l.price_says}</p>
                  )}
                  <div className="flex items-center gap-2 text-xs font-semibold text-ink-muted">
                    <span>{l.category}</span><span>·</span><span>{l.author}</span>
                    {l.sales_count > 0 && <><span>·</span><span>{l.sales_count} sold</span></>}
                  </div>
                  <div className="flex items-center justify-between gap-2 mt-1">
                    <span className="text-sm font-black text-accent" title={l.price_basis || undefined}>{isPriced(l) ? `${l.price_wst.toLocaleString()} WST` : '—'}</span>
                    {l.price_wst > 0 && l.status !== 'held' ? (
                      <button
                        type="button"
                        onClick={e => { e.stopPropagation(); purchase(l); }}
                        disabled={buying === l.id || l.status === 'sold_out'}
                        className="px-3 py-1.5 bg-accent text-accent-ink font-semibold rounded-xl text-xs disabled:opacity-40 hover:scale-105 transition-all"
                      >
                        {buying === l.id ? <Loader2 size={10} className="animate-spin" />
                          : l.status === 'sold_out' ? 'Sold out' : 'Purchase'}
                      </button>
                    ) : (
                      <span className="text-xs font-semibold text-ink-muted">details →</span>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          </>
        )}
      </section>

      {drawerId && (
        <ListingDrawer id={drawerId} onClose={() => { setDrawerId(null); loadListings(); }} />
      )}
    </div>
  );
};

// ── W444 — listing detail drawer: the GET-by-id, PATCH (pricing/editing) and DELETE ops had no
// surface; the §11 compliance verdicts stored on every listing were invisible; and the AI
// price-setting help (no value: G155, FU-3443) ships with the provenance badge (a floor scaffold is refused server-side).
const ListingDrawer: React.FC<{ id: string; onClose: () => void }> = ({ id, onClose }) => {
  const [detail, setDetail] = useState<any>(null);
  const [dErr, setDErr] = useState('');
  const [edit, setEdit] = useState<{ name: string; description: string; price_wst: number } | null>(null);
  const [busy, setBusy] = useState('');
  const [askingRemove, setAskingRemove] = useState(false);   // W968 - the question before a listing is deleted
  const [notice, setNotice] = useState('');
  const [held, setHeld] = useState(false);
  const [valuation, setValuation] = useState<any>(null);

  const load = () =>
    apiJson<any>(`/api/v1/marketplace/listings/${id}`)
      .then(d => { setDetail(d); setEdit({ name: d.name, description: d.description, price_wst: d.price_wst }); setDErr(''); })
      .catch(e => setDErr(errorMessage(e)));
  useEffect(() => { load(); }, [id]);

  const save = async () => {
    if (!edit) return;
    setBusy('save'); setNotice(''); setDErr(''); setHeld(false);
    try {
      //  W1787 — a listing made from an entity's deliverable takes its price from the server's formula: no price is sent
      const body = detail?.price_read ? { name: edit.name, description: edit.description } : edit;
      const d = await apiJson<any>(`/api/v1/marketplace/listings/${id}`, { method: 'PATCH', body });
      setDetail(d); setHeld(d.status === 'held');
      // W492 (FU-182) - this said "re-screened and stays live" for ANY non-held result, including one
      // where the screen RAISED and nothing was screened at all.
      // W492 (refutation) - and the error branch was then UNREACHABLE, because this round also made a
      // failed screen HOLD the listing, so `status === 'held'` matched first and the notice was blank.
      // The reason a listing is held is the thing the owner most needs; it is reported first.
      setNotice(d.compliance?.overall === 'error'
        ? 'Saved — but the §11 screen could not run, so the public text was NOT re-screened and the listing is held until a screen completes.'
        : d.status === 'held' ? ''
        : 'Saved — the public text was re-screened (§11) and stays live.');
    } catch (e) { setDErr(errorMessage(e)); }
    setBusy('');
  };

  const remove = async () => {
    setAskingRemove(false);
    setBusy('del'); setDErr('');
    try {
      //  W1797 (G14): the route asks for the listing's name typed back too; AskPerson held the act until it was
      const d = await apiJson<any>(`/api/v1/marketplace/listings/${id}?confirm=${encodeURIComponent(String(detail?.name ?? ''))}`, { method: 'DELETE' });
      setNotice(d.retired_to_draft ? String(d.note) : 'Listing deleted.');
      if (!d.retired_to_draft) { onClose(); return; }
      load();
    } catch (e) { setDErr(errorMessage(e)); }
    setBusy('');
  };

  const getValuation = async () => {
    setBusy('val'); setDErr(''); setValuation(null);
    try {
      const d = await apiJson<any>('/api/v1/marketplace/value', {
        method: 'POST',
        body: { title: detail?.name ?? '', description: detail?.description ?? '', domain: detail?.category ?? 'general' },
      });
      setValuation(d);
    } catch (e) { setDErr(errorMessage(e)); }   // the 503 floor-refusal is the guard working — shown verbatim
    setBusy('');
  };

  const badge = valuation ? provenanceBadge(valuation.served_by, valuation.is_external) : null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/50" onClick={onClose}>
      <div className="w-full max-w-lg h-full overflow-y-auto bg-overlay border-l border-subtle p-6 space-y-4"
        onClick={e => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-lg font-black text-ink leading-tight">{detail?.name ?? '…'}</h3>
          <button type="button" onClick={onClose} className="text-ink-muted hover:text-ink text-xs font-black uppercase">close</button>
        </div>
        {dErr && (
          <div role="alert" className="flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2">
            <AlertTriangle size={12} className="text-danger shrink-0 mt-0.5" />
            <p className="text-xs font-bold text-danger leading-relaxed">{dErr}</p>
          </div>
        )}
        {held && (
          <div role="alert" className="rounded-xl border border-warn/40 bg-warn/10 px-3 py-2">
            {/* W492 (refutation) - a listing held because the screen RAISED did not FAIL a screen; no
                screen completed. The two reasons are different and the owner acts on them differently. */}
            <p className="text-xs font-bold text-warn leading-relaxed" data-testid="held-reason">
              {detail?.compliance?.overall === 'error'
                ? '§11 screen COULD NOT RUN — nothing about this listing was assessed, so it is held off the marketplace until a screen completes.'
                : '§11 screen FAIL — this edit put the listing on hold, off the marketplace, until a clean re-screen.'}
            </p>
          </div>
        )}
        {notice && <p role="status" className="text-xs font-bold text-accent">{notice}</p>}
        {detail && edit && (
          <>
            <div className="grid grid-cols-2 gap-2 text-xs">
              {[['status', detail.status], ['origin', detail.origin], ['author', detail.author],
                ['category', detail.category], ['tier', detail.tier], ['sales', String(detail.sales_count)],
                ['vsb', detail.vsb_id || '—'], ['certified', detail.certified ? 'yes' : 'no']].map(([k, v]) => (
                <p key={k as string}><span className="font-black uppercase tracking-widest text-ink-muted">{k}:</span> <span className="text-ink-secondary font-bold">{v as string}</span></p>
              ))}
            </div>
            {/* W444 refuter catch: an EMPTY compliance dict rendered an unnamed amber verdict
                pill — implying a screen ran. Only a screen that produced an overall verdict renders. */}
            {detail.compliance?.overall && (
              <div className="p-3 rounded-xl bg-surface border border-subtle">
                {/* W492 (FU-182) - the block was headed "§11 compliance screen" over an emerald pass pill
                    and `framework: status` rows, dropping the screen's own basis ("a screen can refuse
                    and can escalate; it cannot clear") and every per-row reason. All of it renders. */}
                <p className="text-xs font-semibold text-ink-muted mb-1.5" data-testid="screen-heading">
                  §11 keyword screen — not a certification
                </p>
                {/* W483 — this had its own colour ternary and showed a bare 'pass'. One rule for
                    every §11 chip (lib/api.complianceChip), and each row says what it could read. */}
                <p className="text-xs font-bold mb-1">
                  {(() => { const _c = complianceChip(detail.compliance); return (
                    <span className={`px-1.5 py-0.5 rounded text-xs font-black uppercase ${_c.cls}`} title={_c.title}>{_c.label}</span>); })()}
                </p>
                {(detail.compliance.verdicts || []).map((v: any, i: number) => (
                  <p key={i} className="text-xs text-ink-muted" data-testid={`screen-row-${v.framework}`}>{v.framework}: <span className="text-ink-secondary">{v.status}</span>
                    {v.coverage && <span className="text-ink-muted"> [{v.coverage === 'engine' ? 'assessed' : v.coverage === 'vocabulary' ? 'term matched' : v.coverage === 'screen' ? 'screen found nothing' : 'not covered'}]</span>}
                    {v.reason && <span className="block text-ink-muted leading-relaxed">{v.reason}</span>}</p>
                ))}
                {(detail.compliance.coverage_gaps || []).length > 0 && (
                  <p className="text-xs text-warn font-bold mt-1.5" data-testid="screen-coverage-gaps">
                    Nothing here assessed: {(detail.compliance.coverage_gaps || []).join(', ')}.
                  </p>
                )}
                {detail.compliance.basis && (
                  <p className="text-xs text-ink-muted leading-relaxed mt-1.5" data-testid="screen-basis">{detail.compliance.basis}</p>
                )}
                {detail.compliance.overall === 'error' && (
                  <p className="text-xs text-danger font-bold mt-1.5" data-testid="screen-error">
                    The screen could not run{detail.compliance.error ? `: ${detail.compliance.error}` : ''} — nothing about this listing was assessed, and it is held.
                  </p>
                )}
              </div>
            )}
            <div className="space-y-2">
              <p className="text-xs font-semibold text-ink-muted">Edit listing (re-screens public text)</p>
              <input value={edit.name} onChange={e => setEdit({ ...edit, name: e.target.value })} aria-label="listing name"
                className="w-full bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink" />
              <textarea value={edit.description} onChange={e => setEdit({ ...edit, description: e.target.value })} rows={3} aria-label="listing description"
                className="w-full bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink" />
              <div className="flex items-end gap-2">
                {detail.price_read ? (
                  <p data-testid="drawer-price-read" title={detail.price_read.rule}
                    className="text-xs text-ink-muted leading-relaxed max-w-xs">{detail.price_basis}</p>
                ) : (
                <div>
                  <label className="text-xs font-semibold text-ink-muted block mb-1">Set price (WST, virtual; 0 = unpriced)</label>
                  <input type="number" min={0} value={edit.price_wst} onChange={e => setEdit({ ...edit, price_wst: Number(e.target.value) })}
                    aria-label="listing price"
                    className="w-32 bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink" />
                </div>
                )}
                <button type="button" onClick={save} disabled={busy === 'save'}
                  className="px-3 py-2 bg-accent text-accent-ink font-semibold rounded-xl text-xs disabled:opacity-40">
                  {busy === 'save' ? 'Saving…' : 'Save'}
                </button>
                {detail.origin === 'user' && (
                  <button type="button" onClick={() => setAskingRemove(true)} disabled={busy === 'del'}
                    className="px-3 py-2 bg-danger/20 text-danger font-semibold rounded-xl text-xs disabled:opacity-40">
                    Delete listing
                  </button>
                )}
              </div>
              {askingRemove && (
                <AskPerson question={`Delete the listing "${detail.name}"?`} kind="confirmation"
                  options={[
                    { id: 'delete', label: 'Delete the listing', differs: 'a listing with no recorded sales is removed; one with recorded sales is retired to draft instead, and its receipts keep resolving', undo: 'a removed listing cannot be restored; one retired to draft can be published again' },
                    { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
                  ]}
                  typeBack={{ optionId: 'delete', text: String(detail.name ?? ''), label: "Type the listing's name to delete it" }}
                  onChoose={id => { if (id === 'delete') void remove(); else setAskingRemove(false); }} />
              )}
              {detail.origin !== 'user' && (
                <p className="text-xs text-ink-muted italic">catalog-derived listing — it mirrors a registered platform product and cannot be deleted here (edit or unprice it instead)</p>
              )}
            </div>
            <div className="pt-2 border-t border-subtle">
              <div className="mb-2 empty:hidden"><SendOutside doors={['/api/v1/marketplace/value']} /></div>
              <button type="button" onClick={getValuation} disabled={busy === 'val'}
                className="px-3 py-2 bg-surface border border-subtle text-ink-secondary font-semibold rounded-xl text-xs disabled:opacity-40">
                {busy === 'val' ? 'Writing…' : 'Help me set a price'}
              </button>
              <p className="text-xs text-ink-muted mt-1">Questions to ask, what to compare it with, and what you need to fill in. It gives no value and prices nothing; with no model available it refuses.</p>
              {valuation && badge && (
                <div className="mt-2 p-3 rounded-xl bg-surface border border-subtle">
                  <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${badge.cls}`} title={badge.title}>{badge.label}</span>
                  <pre className="text-xs text-ink-secondary whitespace-pre-wrap max-h-48 overflow-y-auto mt-1.5">{valuation.guide}</pre>
                  <p className="text-xs text-warn italic mt-1">{valuation.disclaimer}</p>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
};
