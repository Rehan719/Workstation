import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { Shield, FileText, ShieldCheck, BookOpen, ClipboardCheck } from 'lucide-react';
import { GovernanceHub } from './GovernanceHub';
import { ConstitutionalUI } from './ConstitutionalUI';
import { ComplianceChecker } from './ComplianceChecker';
import { DeliveryMethod } from './DeliveryMethod';
import { MethodAppraisal } from './MethodAppraisal';
import { ReviewRecords } from './ReviewRecords';
import { ReleaseLists } from './ReleaseLists';

// Consolidated Governance & Trust center (§11 live compliance + constitutional gaas) — folds the former
// standalone Governance Hub · Constitution · Compliance pages into one tabbed surface (deep-linkable ?tab=).
const TABS = [
  { id: 'overview',     name: 'Governance',   icon: Shield,      El: GovernanceHub },
  { id: 'constitution', name: 'Constitution', icon: FileText,    El: ConstitutionalUI },
  { id: 'compliance',   name: 'Compliance',   icon: ShieldCheck, El: ComplianceChecker },
  // §P2.10(d) — the delivery method, on the surface the arms-length agency already owns. Beside the
  // constitution on purpose: both are things the platform is held to rather than features it offers.
  { id: 'method',       name: 'Method',       icon: BookOpen,    El: DeliveryMethod },
  { id: 'appraisal',    name: 'Appraisal',    icon: BookOpen,    El: MethodAppraisal },
  // W690 (Owner ruling 2026-10-12) — the records of review: which tools have been reviewed, by what, and the
  // one form that records a review. Beside the method: both are what the platform is held to.
  { id: 'review',       name: 'Review',       icon: ClipboardCheck, El: ReviewRecords },
  // W2702 (the Owner's rulings of 5 Dec 2026) - the lists before public release: the scholar's review of each religious
  // item delivered for review, and every other hold's public condition. A hold is refused while an item gating it is
  // open (B1, the Owner's ruling of 11 Dec 2026: hold by hold).
  { id: 'release',      name: 'Release',      icon: ClipboardCheck, El: ReleaseLists },
] as const;

export const GovernanceCenter: React.FC = () => {
  const [sp, setSp] = useSearchParams();
  const requested = sp.get('tab');
  const active = TABS.some(t => t.id === requested) ? requested! : 'overview';
  const Active = (TABS.find(t => t.id === active) ?? TABS[0]).El;

  return (
    <div className="space-y-6 pb-16">
      <div className="flex items-center gap-2 flex-wrap border-b border-subtle pb-3">
        {TABS.map(t => (
          <button
            key={t.id}
            type="button"
            onClick={() => setSp(t.id === 'overview' ? {} : { tab: t.id }, { replace: true })}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition-all ${
              active === t.id ? 'bg-accent text-accent-ink shadow-lg shadow-aura/20' : 'text-ink-muted hover:text-ink hover:bg-surface/50'
            }`}
          >
            <t.icon size={14} /> {t.name}
          </button>
        ))}
      </div>
      <Active />
    </div>
  );
};
