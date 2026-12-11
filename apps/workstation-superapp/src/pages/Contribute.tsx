import React from 'react';
import { Card, Badge, Button } from '@workstation/ui';
import { Github, Globe, MessageSquare, History, Info, ChevronRight, Zap, Star, Users, Terminal, BookOpen, HeartPulse } from 'lucide-react';
import { motion } from 'framer-motion';
import { MyFeedback } from '../components/MyFeedback';   // W1674 - the person's own feedback, with its state word

const REPO = 'https://github.com/Rehan719/Workstation';
const openExternal = (url: string) => window.open(url, '_blank', 'noopener,noreferrer');

export const Contribute: React.FC = () => {
  return (
    <div className="space-y-12 pb-24">
      <header className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-end gap-6">
        <div>
          <h1 className="text-3xl @[480px]:text-4xl @[680px]:text-6xl font-black mb-1 text-white tracking-tighter break-words">Contributor Portal</h1>
          {/* W493 (refutation) - the header still asserted community governance on the same page that
              now states no such bodies exist and no contribution process is wired. */}
          <p className="text-aura font-black uppercase text-[10px] tracking-[0.3em]">Built in the open • governed by the Board and Change Control</p>
        </div>
        <div className="flex gap-4 flex-wrap shrink-0">
           <Button onClick={() => openExternal(REPO)} variant="outline"><Github size={18} /> View Source</Button>
           <Button onClick={() => openExternal(REPO)} className="bg-white text-sovereign shadow-xl">
              <Star size={18} /> Star Repository
           </Button>
        </div>
      </header>

      <div className="grid grid-cols-1 @[440px]:grid-cols-12 gap-10">
         <main className="@[440px]:col-span-8 space-y-10">
            <Card className="p-10 space-y-10 bg-aura/5 border-aura/10 relative overflow-hidden">
               <div className="absolute top-0 right-0 p-10 opacity-5">
                  <Github size={120} className="text-white" />
               </div>
               <div className="space-y-4 relative z-10">
                  <h3 className="text-3xl font-black text-white uppercase tracking-tight">Build the Digital Civilisation</h3>
                  <p className="text-lg text-slate-400 font-bold leading-relaxed max-w-2xl">
                     {/* W493 (FU-204, sweep S7.9, C4) - "v3.0" is a stale identity string and
                         "community-driven ecosystem" described a community that does not exist: this
                         same page states no contribution registry and no RFC feed is connected. */}
                     Workstation IDBO is built in the open by its Owner. Nothing here is wired to a
                     public contribution process yet — the registry and RFC feed below are not connected.
                  </p>
               </div>
               <div className="grid grid-cols-1 md:grid-cols-2 gap-6 relative z-10">
                  {[
                    { title: 'Genomic Core', desc: 'Enhance the hash-chained audit log and the GRN engine.', icon: Zap },
                    { title: 'Domains', desc: 'Build tools for the six domains: Religion, Science, Education, Law, Employment and Care.', icon: HeartPulse },
                    { title: 'Orchestration', desc: 'Optimize L9 swarms and L10 evolution.', icon: Terminal },
                    // W3300 (AP-01) - this card asked for contributions to the platform's ACP and A2A specs, which it does not have
                    { title: 'Standards', desc: 'Help bring in the official agent protocols. The platform speaks none of A2A or ACP today.', icon: BookOpen },
                  ].map(area => (
                    <div key={area.title} className="p-6 rounded-[2rem] bg-slate-950 border border-slate-900 group hover:border-aura/30 transition-all">
                       <div className="w-12 h-12 rounded-2xl bg-slate-900 flex items-center justify-center text-aura group-hover:bg-aura group-hover:text-sovereign transition-all mb-4">
                          <area.icon size={24} />
                       </div>
                       <h4 className="text-lg font-black text-white mb-1 uppercase tracking-tight">{area.title}</h4>
                       <p className="text-xs font-bold text-slate-500 leading-relaxed">{area.desc}</p>
                    </div>
                  ))}
               </div>
            </Card>

            <Card className="p-10 space-y-10">
               <div className="flex justify-between items-center">
                  <h3 className="text-2xl font-black text-white flex items-center gap-4 uppercase tracking-tight">
                     <History size={24} className="text-aura" />
                     Recent RFCs
                  </h3>
                  <Button onClick={() => openExternal(`${REPO}/discussions`)} variant="outline" className="text-[10px]">View RFC Archive</Button>
               </div>
               {/* W412 — two invented RFCs were listed here, one marked "Ratified", with relative
                   dates ("2h ago", "1d ago") that made them read as live activity. No RFC feed is
                   connected; the archive button above links to the real repo discussions. */}
               <p className="text-xs text-slate-500 font-semibold leading-relaxed">
                  No RFC feed is connected. Open the archive above to see real discussions.
               </p>
            </Card>
         </main>

         <aside className="@[440px]:col-span-4 space-y-10">
            <Card className="p-10 space-y-8">
               <h4 className="text-xl font-black flex items-center gap-3">
                  <Users size={20} className="text-aura" />
                  Community Vitals
               </h4>
               {/* W412 — "External Contributors 142", "Adopting Projects 12" and "Open Issues 24"
                   were rendered here as live community figures. Nothing counts contributors,
                   adopters or issues; all three were literals. */}
               <p className="text-xs text-slate-500 font-semibold leading-relaxed">
                  No contribution registry is connected, so no community counts are shown.
               </p>
            </Card>

            {/* W1674 - what the person left, its label and what became of it (never the administrator's note) */}
            <Card className="p-10 space-y-4">
               <MyFeedback />
            </Card>

            <Card className="p-10 bg-slate-950 border-slate-900 space-y-8">
               <div className="flex items-center gap-4 text-aura">
                  <MessageSquare size={24} />
                  <h4 className="text-xl font-black uppercase tracking-tight">Join the Discussion</h4>
               </div>
               <div className="space-y-4">
                  {/* W1033 - there is no forum and no chat server: the two buttons here only said "not implemented".
                      The discussion that exists is the repository's */}
                  <p className="text-xs text-slate-500 font-semibold leading-relaxed" data-testid="contribute-no-forum">
                     There is no forum and no chat server. Discussion is on the repository.
                  </p>
                  <Button onClick={() => openExternal(`${REPO}/discussions`)} variant="outline" className="w-full py-4 text-[10px]">Open the repository's discussions</Button>
               </div>
            </Card>

            <Card className="p-8 border-slate-800">
               <div className="flex items-center gap-4 text-slate-500">
                  <Info size={24} />
                  <p className="text-[10px] font-black uppercase tracking-widest leading-relaxed">
                     {/* W493 (FU-204) - neither body exists: no match for either name anywhere under
                         agentic_core/. Governance that DOES exist is the Board and Change Control. */}
                     Governance runs through the Board of Directors and the arms-length Change Control
                     Agency. There is no council or steering committee — those bodies do not exist.
                  </p>
               </div>
            </Card>
         </aside>
      </div>
    </div>
  );
};
