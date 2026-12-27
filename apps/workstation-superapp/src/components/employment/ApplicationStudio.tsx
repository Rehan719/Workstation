import { SendOutside } from '../SendOutside';   // FU-9752 - the person's own tick, for this one request
import React, { useEffect, useState } from 'react';
import axios from 'axios';
import {
  FileStack, FileText, Star, Target, ClipboardList, BookOpen, Mic,
  FileSignature, GraduationCap, ShieldCheck, UploadCloud, Trash2, Download,
  CheckSquare, Square, Loader2, Sparkles, Link as LinkIcon, Globe, Linkedin, Wand2,
  Search, Briefcase, MapPin, CircleCheck, ScrollText
} from 'lucide-react';
import { Card, Button } from '@workstation/ui';
import { provenanceBadge, provenanceLine } from '../../lib/api';
import { ReviewOptions } from '../ReviewOptions';   // W925 (P5.15 release)
import { describeReadFailure } from '../ReadFailures';   // W960 (FU-1181)
import { errorMessage } from '../../lib/api';   // W1026 - a failure said as what it was
import { AskPerson } from '../AskPerson';   // G58 (FU-2703) - a file's delete asked by its words
import { FILE_WORDS } from '../../lib/deleteWords';
import { RichText } from '../RichText';   // W1255 - a generated document is rendered, never raw markdown

interface IngestedFile {
  file_id: string;
  filename: string;
  category?: string;
  timestamp: string;
}

interface GeneratedDoc {
  output_id: string;
  output_type: string;
  title: string;
  content: string;
  timestamp: string;
  ai_provenance?: { served_by?: string | null; is_external?: boolean };   // W454 — rendered, not dropped
  unsupported_specifics?: string[];   // P3.23 — numbers/years in the output that the recorded profile does not contain
}

interface ClassificationNotice {
  filename: string;
  label: string;
  // W489 (sweep S12.1, C3) — NULLABLE, because 'nobody classified this' has to be sayable. The old
  // non-null number could not represent absence, so the page rendered the API's fallback 0.7 as
  // '(70% confidence)' for a file no classifier had read.
  confidence: number | null;
  reasoning?: string;
  category?: string;   // W489 (refutation) — the CATEGORY decides what was classified, not the confidence
  readBasis?: string | null;   // W856 (FU-1059) - how much of the file the classification was made on
}

// W454 — an ILLUSTRATIVE example listing: no url, no posting date (they were invented), a salary estimate
interface JobListing {
  listing_id: string;
  //  W1026 - what the reply left out comes back as null, never a stand-in ("Position", "Company", "Remote")
  title: string | null;
  company: string | null;
  location: string | null;
  salary_estimate?: string | null;
  tags: string[];
  description: string;
  illustrative?: boolean;
  basis?: string;
}

const INPUT_SLOTS = [
  { id: 'cv_history', label: 'Old CVs', icon: FileStack },
  { id: 'past_applications', label: 'Past Applications', icon: FileText },
  { id: 'star_examples', label: 'STAR Examples', icon: Star },
  { id: 'job_ad', label: 'Target Job Ad', icon: Target },
  { id: 'job_description', label: 'Job Description', icon: ScrollText },
  { id: 'person_spec', label: 'Person Specification', icon: ClipboardList },
  { id: 'application_guidance', label: 'Application Guidance', icon: BookOpen },
  { id: 'interview_prep_materials', label: 'Interview Prep Materials', icon: Mic },
];

const OUTPUT_TYPES = [
  { id: 'cv', label: 'CV', icon: FileText },
  { id: 'cover_letter', label: 'Cover Letter', icon: FileSignature },
  { id: 'supporting_statement', label: 'Supporting Statement', icon: ClipboardList },
  { id: 'application_form', label: 'Application Forms', icon: FileStack },
  { id: 'interview_prep', label: 'Interview Preparation', icon: Mic },
  { id: 'new_job_prep', label: 'New Job Preparation', icon: GraduationCap },
  { id: 'in_job_support', label: 'In-Job Support', icon: ShieldCheck },
  { id: 'linkedin_profile', label: 'LinkedIn Profile', icon: Linkedin },
];

// W470 — the title is the registry's (the Employment hub passes toolsFor('/employment')['studio'].title)
export const ApplicationStudio: React.FC<{ title: string }> = ({ title }) => {
  const [uploads, setUploads] = useState<IngestedFile[]>([]);
  //  W960 (FU-1181) - a failed read of the uploads is said: the list below is then not the uploads there are
  const [uploadsErr, setUploadsErr] = useState('');
  const [uploadingSlot, setUploadingSlot] = useState<string | null>(null);
  const [classifying, setClassifying] = useState(false);
  const [classificationNotices, setClassificationNotices] = useState<ClassificationNotice[]>([]);
  const [companyWebsite, setCompanyWebsite] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [instructions, setInstructions] = useState('');
  const [selectedOutputs, setSelectedOutputs] = useState<string[]>([]);
  const [generating, setGenerating] = useState(false);
  const [results, setResults] = useState<GeneratedDoc[] | null>(null);
  const [careerRefusal, setCareerRefusal] = useState('');
  // W495 (FU-124, S12.2) - uploads this platform could not read contribute NOTHING to these outputs.
  // Before this round they arrived as invented text ("Primary topics identified: ..."), so the studio
  // wrote an application "from" a CV nobody had read. The user is told which files were not used.
  const [unread, setUnread] = useState<{ filename: string; status: string; basis: string }[]>([]);
  const [unreadBasis, setUnreadBasis] = useState('');
  const [jobQuery, setJobQuery] = useState('');
  const [jobSearching, setJobSearching] = useState(false);
  const [jobResults, setJobResults] = useState<JobListing[] | null>(null);
  // W574 (M1 R5.1) — none_basis: WHY a search produced nothing. A bare zero here reads as "no roles
  // match", which is a claim about the job market; the truth is that every line the floor returned
  // was the prompt's own field template, which is a claim about this deployment.
  const [jobSearchMeta, setJobSearchMeta] = useState<{ query: string; basis?: string; total?: number; none_basis?: string | null; ai_provenance?: { served_by?: string | null; is_external?: boolean };
    // W856 (FU-1059) - how much of what the person supplied the search read, and a sentence when it was not all of it
    read_basis?: string | null; read_cut?: string | null } | null>(null);
  const [jobSearchError, setJobSearchError] = useState('');
  //  W1026 - an action's failure, said beside the action and by what it was: five were alert()s with a fixed
  //  sentence and no reason. Each action clears the last one when it starts
  const [asking, setAsking] = useState<{ file_id: string; filename: string } | null>(null);   // G58 (FU-2703)
  const [actionErr, setActionErr] = useState<{ at: 'files' | 'listing' | 'generate'; text: string } | null>(null);
  const [usingListingUrl, setUsingListingUrl] = useState<string | null>(null);
  const [usedListingUrls, setUsedListingUrls] = useState<string[]>([]);

  const fetchUploads = async () => {
    try {
      const resp = await axios.get('/api/v1/ingest/list');
      setUploads(resp.data);
      setUploadsErr('');
    } catch (e) {
      setUploadsErr(`Your uploads could not be read, so the list below may not be what is there: ${describeReadFailure(e)}`);
    }
  };

  useEffect(() => {
    fetchUploads();
  }, []);

  const handleUpload = async (slotId: string, e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    setUploadingSlot(slotId);
    setActionErr(null);
    try {
      for (const file of Array.from(files)) {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('category', slotId);
        await axios.post('/api/v1/ingest/', formData);
      }
      await fetchUploads();
    } catch (err) {
      setActionErr({ at: 'files', text: `The upload failed: ${errorMessage(err)}` });
    } finally {
      setUploadingSlot(null);
      e.target.value = '';
    }
  };

  const handleAutoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    setClassifying(true);
    setActionErr(null);
    try {
      const notices: ClassificationNotice[] = [];
      for (const file of Array.from(files)) {
        const formData = new FormData();
        formData.append('file', file);
        const resp = await axios.post('/api/v1/career/uploads/auto', formData);
        const category: string = resp.data.classification.category;
        const label = INPUT_SLOTS.find(s => s.id === category)?.label || 'Uncategorized';
        notices.push({
          filename: resp.data.filename,
          label,
          confidence: resp.data.classification.confidence ?? null,
          reasoning: resp.data.classification.reasoning,
          category,
          readBasis: resp.data.read_basis ?? null,
        });
      }
      setClassificationNotices(notices);
      await fetchUploads();
    } catch (err) {
      setActionErr({ at: 'files', text: `The files were not sorted: ${errorMessage(err)}` });
    } finally {
      setClassifying(false);
      e.target.value = '';
    }
  };

  const handleDelete = async (fileId: string) => {
    setActionErr(null);
    try {
      await axios.delete(`/api/v1/ingest/${fileId}`, { params: { confirm: FILE_WORDS } });   // G58 (FU-2703)
      await fetchUploads();
    } catch (err) {
      setActionErr({ at: 'files', text: `The file was not removed: ${errorMessage(err)}` });
    }
  };

  const toggleOutput = (id: string) => {
    setSelectedOutputs(prev => prev.includes(id) ? prev.filter(o => o !== id) : [...prev, id]);
  };

  const allOutputsSelected = selectedOutputs.length === OUTPUT_TYPES.length;
  const toggleSelectAllOutputs = () => {
    setSelectedOutputs(allOutputsSelected ? [] : OUTPUT_TYPES.map(o => o.id));
  };

  const handleGenerate = async () => {
    if (selectedOutputs.length === 0) { setActionErr({ at: 'generate', text: 'Select at least one output to generate.' }); return; }
    setActionErr(null);
    setGenerating(true);
    setResults(null);
    try {
      const fileIds = uploads
        .filter(u => INPUT_SLOTS.some(s => s.id === u.category))
        .map(u => u.file_id);
      const resp = await axios.post('/api/v1/career/generate', {
        file_ids: fileIds,
        company_website: companyWebsite,
        linkedin_url: linkedinUrl,
        instructions,
        output_types: selectedOutputs,
      });
      setResults(resp.data.results);
      //  P3.23 — a refusal (nothing recorded) is SAID, never shown as an empty success
      setCareerRefusal(resp.data.refused ? String(resp.data.basis || 'refused') : '');
      setUnread(resp.data.unread_files || []);
      setUnreadBasis(resp.data.unread_basis || '');
    } catch (err) {
      setActionErr({ at: 'generate', text: `Nothing was generated: ${errorMessage(err)}` });
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = (doc: GeneratedDoc) => {
    // W490 (sweep S12.11, C7) — the amber 'structured floor — not model analysis' badge sits beside
    // this document on screen, and the .md the user actually keeps carried only the floor's own
    // marker ('owned, no external dependency'), which reads as an owned AI engine having written it.
    // A badge in the DOM is not a label on the text: the text leaves without it. Same one line every
    // other export surface uses since W485.
    const blob = new Blob([
      provenanceLine(doc.ai_provenance?.served_by, doc.ai_provenance?.is_external) + doc.content,
    ], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${doc.output_type}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleJobSearch = async () => {
    setJobSearching(true);
    setJobSearchError('');
    setActionErr(null);
    setJobResults(null);
    try {
      const fileIds = uploads
        .filter(u => INPUT_SLOTS.some(s => s.id === u.category))
        .map(u => u.file_id);
      const resp = await axios.post('/api/v1/career/job-search', {
        file_ids: fileIds,
        instructions,
        query: jobQuery,
        limit: 12,
      });
      setJobResults(resp.data.results);
      setJobSearchMeta({ query: resp.data.query, basis: resp.data.basis, total: resp.data.total, none_basis: resp.data.none_basis, ai_provenance: resp.data.ai_provenance,
        read_basis: resp.data.read_basis ?? null, read_cut: resp.data.read_cut ?? null });
    } catch (err) {
      setJobSearchError(`The example listings were not synthesised: ${errorMessage(err)}`);
    } finally {
      setJobSearching(false);
    }
  };

  const handleUseListing = async (listing: JobListing) => {
    setUsingListingUrl(listing.listing_id);
    setActionErr(null);
    try {
      await axios.post('/api/v1/career/job-search/use', {
        title: listing.title ?? '',
        company: listing.company ?? '',
        location: listing.location ?? '',
        listing_id: listing.listing_id,
        description: listing.description,
        salary_estimate: listing.salary_estimate ?? null,
      });
      setUsedListingUrls(prev => [...prev, listing.listing_id]);
      await fetchUploads();
    } catch (err) {
      setActionErr({ at: 'listing', text: `The listing was not attached as the Target Job Ad: ${errorMessage(err)}` });
    } finally {
      setUsingListingUrl(null);
    }
  };

  return (
    <div className="space-y-10">
      <div>
        <h3 className="text-2xl font-black text-ink uppercase tracking-tight mb-2">{title}</h3>
        <p className="text-ink-muted font-bold text-sm">Upload your materials, then generate tailored application outputs.</p>
        {/* W925 (P5.15 release) - both options for each career tool, before it is used: the sorting of an upload,
            the generation of the documents, and the search below */}
        <ReviewOptions endpoint="/api/v1/career/uploads/auto" />
        <ReviewOptions endpoint="/api/v1/career/generate" />
      </div>

      <div id="input-materials-section" className="space-y-4">
        <label className="text-xs font-black text-ink-muted uppercase tracking-widest">Input Materials</label>
        {uploadsErr && <p role="alert" data-testid="uploads-read-failed" className="text-xs text-danger font-bold">{uploadsErr}</p>}
        {asking && (
        <AskPerson question={`Delete the file ${asking.filename}?`} kind="confirmation"
          options={[
            { id: 'delete', label: 'Delete it', differs: 'the uploaded file and its row are removed from this platform',
              undo: 'it cannot be undone: nothing is kept to restore it' },
            { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'delete', text: FILE_WORDS, label: `Type "${FILE_WORDS}" to delete it` }}
          onChoose={id => { const f = asking; setAsking(null); if (id === 'delete') void handleDelete(f.file_id); }} />
        )}
        {actionErr?.at === 'files' && <p role="alert" data-testid="studio-files-failed" className="text-xs text-danger font-bold">{actionErr.text}</p>}
        <div className="grid grid-cols-1 @lg:grid-cols-2 @3xl:grid-cols-3 gap-4">
          {INPUT_SLOTS.map(slot => {
            const slotFiles = uploads.filter(u => u.category === slot.id);
            return (
              <div key={slot.id} className="p-4 rounded-2xl bg-surface border border-subtle space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-ink-secondary">
                    <slot.icon size={14} className="text-accent" />
                    <span className="text-xs font-black uppercase tracking-widest">{slot.label}</span>
                  </div>
                  <label
                    htmlFor={`upload-${slot.id}`}
                    className="flex items-center gap-1.5 px-2.5 py-1.5 bg-surface-raised hover:bg-slate-700 text-accent rounded-lg text-xs font-semibold cursor-pointer transition-colors"
                  >
                    {uploadingSlot === slot.id ? <Loader2 size={11} className="animate-spin" /> : <UploadCloud size={11} />}
                    Upload
                  </label>
                  <input
                    id={`upload-${slot.id}`}
                    type="file"
                    multiple
                    className="hidden"
                    onChange={(e) => handleUpload(slot.id, e)}
                  />
                </div>
                {slotFiles.length > 0 ? (
                  <ul className="space-y-1.5">
                    {slotFiles.map(f => (
                      <li key={f.file_id} className="flex items-center justify-between gap-2 text-xs text-ink-muted font-bold">
                        <span className="truncate">{f.filename}</span>
                        <button type="button" onClick={() => setAsking({ file_id: f.file_id, filename: f.filename })} aria-label={`Remove ${f.filename}`} title={`Remove ${f.filename}`} className="text-ink-muted hover:text-danger shrink-0">
                          <Trash2 size={11} />
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted font-bold">No files yet.</p>
                )}
              </div>
            );
          })}
        </div>

        {(() => {
          const uncategorized = uploads.filter(u => u.category === 'uncategorized');
          return (
            <div className="p-4 rounded-2xl bg-surface border border-dashed border-subtle space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-ink-secondary">
                  <Wand2 size={14} className="text-accent" />
                  <span className="text-xs font-black uppercase tracking-widest">Miscellaneous (Auto-Categorize)</span>
                </div>
                <label
                  htmlFor="upload-misc-auto"
                  className="flex items-center gap-1.5 px-2.5 py-1.5 bg-surface-raised hover:bg-slate-700 text-accent rounded-lg text-xs font-semibold cursor-pointer transition-colors"
                >
                  {classifying ? <Loader2 size={11} className="animate-spin" /> : <UploadCloud size={11} />}
                  Upload
                </label>
                <input
                  id="upload-misc-auto"
                  type="file"
                  multiple
                  className="hidden"
                  onChange={handleAutoUpload}
                />
              </div>
              <p className="text-xs text-ink-muted font-bold leading-relaxed">
                Drop uncategorised material here. Each file is read and filed into the matching category above when it can be
                classified; when it cannot, it is listed as unresolved rather than filed under a guess.
              </p>
              {classificationNotices.length > 0 && (
                <ul className="space-y-1.5">
                  {classificationNotices.map((n, i) => (
                    <li key={`${n.filename}-${i}`} className="text-xs text-accent font-bold">
                      {/* (refutation) This branched on CONFIDENCE, so a file the classifier really did
                          categorise — but gave no confidence for — was reported as not classified, while
                          the Unresolved list below (which keys on the category) correctly left it out.
                          The two halves of one screen contradicted each other. The category decides. */}
                      {n.category !== 'uncategorized' ? (
                        <>"{n.filename}" classified as <span className="text-ink">{n.label}</span>
                          {n.confidence != null
                            ? <> ({Math.round(n.confidence * 100)}% confidence)</>
                            : <span className="text-ink-muted"> (no confidence was returned)</span>}</>
                      ) : (
                        <span className="text-warn">"{n.filename}" was NOT classified — {n.reasoning || 'nothing was read from it'}</span>
                      )}
                      {n.readBasis && <span className="block text-xs text-ink-muted font-normal" data-testid="classify-read-basis">{n.readBasis}</span>}
                    </li>
                  ))}
                </ul>
              )}
              {uncategorized.length > 0 && (
                <div className="pt-2 border-t border-subtle space-y-1.5">
                  <p className="text-xs text-ink-muted font-black uppercase tracking-widest">Unresolved ({uncategorized.length})</p>
                  <ul className="space-y-1.5">
                    {uncategorized.map(f => (
                      <li key={f.file_id} className="flex items-center justify-between gap-2 text-xs text-ink-muted font-bold">
                        <span className="truncate">{f.filename}</span>
                        <button type="button" onClick={() => setAsking({ file_id: f.file_id, filename: f.filename })} aria-label={`Remove ${f.filename}`} title={`Remove ${f.filename}`} className="text-ink-muted hover:text-danger shrink-0">
                          <Trash2 size={11} />
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          );
        })()}
      </div>

      <div className="grid grid-cols-1 @lg:grid-cols-2 gap-4">
        <div className="space-y-2">
          <label className="text-xs font-semibold text-ink-muted flex items-center gap-1.5">
            <Globe size={11} /> Company Website
          </label>
          <input
            value={companyWebsite}
            onChange={(e) => setCompanyWebsite(e.target.value)}
            placeholder="https://company.com"
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-xs text-ink outline-none focus:border-accent"
          />
        </div>
        <div className="space-y-2">
          <label className="text-xs font-semibold text-ink-muted flex items-center gap-1.5">
            <Linkedin size={11} /> LinkedIn Profile Link
          </label>
          <input
            value={linkedinUrl}
            onChange={(e) => setLinkedinUrl(e.target.value)}
            placeholder="https://linkedin.com/in/your-profile"
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-xs text-ink outline-none focus:border-accent"
          />
        </div>
      </div>

      <div className="space-y-2">
        <label className="text-xs font-semibold text-ink-muted flex items-center gap-1.5">
          <LinkIcon size={11} /> Instructions
        </label>
        <textarea
          value={instructions}
          onChange={(e) => setInstructions(e.target.value)}
          placeholder="e.g. Targeting a Senior Backend Engineer role, emphasise leadership and distributed systems experience..."
          rows={4}
          className="w-full bg-surface border border-subtle rounded-2xl p-4 text-xs text-ink outline-none focus:border-accent resize-none"
        />
      </div>

      <div id="job-search-engine-section" className="space-y-4 p-5 rounded-2xl bg-surface border border-subtle">
        <div>
          <label className="text-xs font-semibold text-ink-muted flex items-center gap-1.5">
            <Briefcase size={11} /> Job Search Engine
          </label>
          <p className="text-xs text-ink-muted font-bold mt-1 leading-relaxed">
            AI-synthesised example listings — <b>not a live job board</b>. They illustrate the kind of role your materials point to (or your search terms); no listing links to a real advert, and every employer, role and figure must be verified independently before you rely on it.
          </p>
          <ReviewOptions endpoint="/api/v1/career/job-search" />
        </div>
        <SendOutside doors={['/api/v1/career/job-search']} testId="send-outside-search" />
        <div className="flex gap-2">
          <input
            value={jobQuery}
            onChange={(e) => setJobQuery(e.target.value)}
            placeholder="Optional: override search terms (e.g. remote senior react developer)"
            className="flex-1 bg-overlay border border-subtle rounded-2xl p-4 text-xs text-ink outline-none focus:border-accent"
            onKeyDown={(e) => { if (e.key === 'Enter') handleJobSearch(); }}
          />
          <Button onClick={handleJobSearch} disabled={jobSearching} className="bg-accent text-accent-ink px-5 shrink-0">
            {jobSearching ? <Loader2 className="animate-spin" size={16} /> : <Search size={16} />}
          </Button>
        </div>

        {jobSearchError && <p role="alert" data-testid="job-search-failed" className="text-xs text-danger font-bold">{jobSearchError}</p>}
        {actionErr?.at === 'listing' && <p role="alert" data-testid="studio-listing-failed" className="text-xs text-danger font-bold">{actionErr.text}</p>}

        {jobSearchMeta && (
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-xs text-ink-muted font-black uppercase tracking-widest">
              Synthesised {jobSearchMeta.total ?? 0} illustrative listing{jobSearchMeta.total === 1 ? '' : 's'} for "{jobSearchMeta.query}" — no sources searched
            </p>
            {jobSearchMeta.ai_provenance && (() => { const b = provenanceBadge(jobSearchMeta.ai_provenance?.served_by, jobSearchMeta.ai_provenance?.is_external); return <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
          </div>
        )}
        {/* W856 (FU-1059) - a profile the search could not read whole is said, never cut silently */}
        {jobSearchMeta?.read_cut && (
          <p data-testid="job-search-read-cut" className="text-xs text-warn font-semibold leading-relaxed mt-2" title={jobSearchMeta.read_basis ?? undefined}>
            {jobSearchMeta.read_cut}
          </p>
        )}
        {/* W574 (M1 R5.1) — an absence that would otherwise read as a fact. */}
        {jobSearchMeta?.none_basis && (
          <p data-testid="job-search-none-basis" className="text-xs text-warn font-semibold leading-relaxed mt-2">
            {jobSearchMeta.none_basis}
          </p>
        )}

        {/* W1026 - the route says why there is none (none_basis, above); "Try broadening your terms" named a cause
            nobody measured */}
        {jobResults && jobResults.length === 0 && jobSearchMeta?.ai_provenance?.served_by === 'native' && (
          <p className="text-xs text-ink-muted font-bold" data-testid="job-search-floor">
            No example listings were synthesised — the deterministic native floor served this search and cannot compose listings; an owned model is needed for examples.
          </p>
        )}

        {jobResults && jobResults.length > 0 && (
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {jobResults.map(listing => {
              const used = usedListingUrls.includes(listing.listing_id);
              return (
                <div key={listing.listing_id} className="p-3 rounded-xl bg-overlay/60 border border-subtle space-y-2">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-xs font-black text-ink truncate">{listing.title || 'no title given'}</p>
                      <p className="text-xs text-ink-muted font-bold flex items-center gap-1.5 mt-0.5">
                        {listing.company || 'employer not stated'} <span className="text-ink-muted">·</span>
                        <MapPin size={9} className="inline" /> {listing.location || 'Not specified'}
                        {listing.salary_estimate && <><span className="text-ink-muted">·</span> est. {listing.salary_estimate}</>}
                      </p>
                    </div>
                    <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-warn/15 text-warn shrink-0" title={listing.basis || 'AI-synthesised example — not a live advert'}>illustrative · no live URL</span>
                  </div>
                  <p className="text-xs text-ink-muted leading-relaxed line-clamp-3">{listing.description}</p>
                  {used ? (
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ok">
                      <CircleCheck size={12} /> Attached as Target Job Ad (illustrative)
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleUseListing(listing)}
                      disabled={usingListingUrl === listing.listing_id}
                      className="flex items-center gap-1.5 px-2.5 py-1.5 bg-surface-raised hover:bg-slate-700 text-accent rounded-lg text-xs font-semibold transition-colors"
                    >
                      {usingListingUrl === listing.listing_id ? <Loader2 size={11} className="animate-spin" /> : <Target size={11} />}
                      Use as Target Job Ad
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <label className="text-xs font-black text-ink-muted uppercase tracking-widest">Outputs ({selectedOutputs.length} selected)</label>
          <button type="button" onClick={toggleSelectAllOutputs} className="flex items-center gap-1.5 text-xs font-semibold text-accent hover:text-ink transition-colors">
            {allOutputsSelected ? <CheckSquare size={12} /> : <Square size={12} />}
            {allOutputsSelected ? 'Clear All' : 'Select All'}
          </button>
        </div>
        <div className="grid grid-cols-2 @2xl:grid-cols-4 gap-3">
          {OUTPUT_TYPES.map(o => {
            const active = selectedOutputs.includes(o.id);
            const activeClass = 'p-3 rounded-2xl border flex flex-col items-center gap-2 transition-all bg-accent text-accent-ink border-accent';
            const inactiveClass = 'p-3 rounded-2xl border flex flex-col items-center gap-2 transition-all bg-surface border-subtle text-ink-muted hover:border-subtle';
            return active ? (
              <button type="button" key={o.id} onClick={() => toggleOutput(o.id)} aria-pressed="true" className={activeClass}>
                <o.icon size={18} />
                <span className="text-xs font-semibold text-center leading-tight">{o.label}</span>
              </button>
            ) : (
              <button type="button" key={o.id} onClick={() => toggleOutput(o.id)} aria-pressed="false" className={inactiveClass}>
                <o.icon size={18} />
                <span className="text-xs font-semibold text-center leading-tight">{o.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <SendOutside doors={['/api/v1/career/generate']} />
      <Button onClick={handleGenerate} disabled={generating || selectedOutputs.length === 0} className="w-full bg-white text-accent-ink py-6 shadow-2xl shadow-white/5">
        {generating ? <Loader2 className="animate-spin mr-2" /> : <Sparkles className="mr-2" size={18} />}
        {generating ? 'Generating...' : `Generate${selectedOutputs.length > 1 ? ` (${selectedOutputs.length} outputs)` : ''}`}
      </Button>

      {actionErr?.at === 'generate' && <p role="alert" data-testid="studio-generate-failed" className="text-xs text-danger font-bold">{actionErr.text}</p>}
      {careerRefusal && <p className="text-xs text-warn" data-testid="career-refused">{careerRefusal}</p>}
      {results && (
        <div className="space-y-4 pt-6 border-t border-subtle">
          {unread.length > 0 && (
            <div className="p-3 rounded-xl bg-warn/10 border border-warn/30" data-testid="studio-unread-files">
              <p className="text-xs font-semibold text-warn">
                {unread.length} uploaded file(s) were NOT used
              </p>
              <p className="text-xs text-warn mt-1 leading-relaxed">{unreadBasis}</p>
              <ul className="mt-1 space-y-0.5">
                {unread.map(u => (
                  <li key={u.filename} className="text-xs text-ink-muted" title={u.basis}>
                    {u.filename} — {u.status.replace(/_/g, ' ').toLowerCase()}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {results.map(doc => (
            <div key={doc.output_id} className="p-5 rounded-2xl bg-surface border border-subtle space-y-3">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <p className="text-xs font-semibold text-accent flex items-center gap-2">{doc.title}
                  {/* W454 — every generated document says who served it (it rendered with no provenance) */}
                  {doc.ai_provenance && (() => { const b = provenanceBadge(doc.ai_provenance?.served_by, doc.ai_provenance?.is_external); return <span className={`text-xs font-black normal-case tracking-normal px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                </p>
                <button
                  type="button"
                  onClick={() => handleDownload(doc)}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-accent text-accent-ink rounded-lg text-xs font-black uppercase tracking-widest"
                >
                  <Download size={11} /> Download
                </button>
              </div>
              {doc.unsupported_specifics && doc.unsupported_specifics.length > 0 && (
                <p className="text-xs text-danger" data-testid="career-unsupported">
                  Not in your recorded profile — check before you send: {doc.unsupported_specifics.join(', ')}
                </p>
              )}
              {/* W1255 - the document (a CV, a cover letter and the rest), rendered by the shared renderer: set in a
                  <pre> as it came, the floor's frame reached the person on /employment as raw markdown */}
              <div data-testid="studio-doc-content" className="text-xs text-ink-secondary leading-relaxed max-h-64 overflow-y-auto bg-overlay/50 rounded-xl p-4 space-y-1">
                <RichText text={doc.content} />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
