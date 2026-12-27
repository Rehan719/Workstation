import logging
import json
import re
import os
from typing import List, Dict, Any, Optional, AsyncIterator
from agentic_core import design_tokens as _dt2411     # W2411 (G14; P11.19 clause 4)
from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from agentic_core.auth.core import get_current_user, user_can_access     # W886 (FU-995, FU-1061)
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
import datetime
import uuid

from agentic_core.store_paths import DATA_DIR
from agentic_core.ai.gateway import gateway
from agentic_core.ai.forecast_rule import NO_FIGURES, assumptions_asked, figures_dropped     # G165 (FU-3443)
#  W1020 - the two template modules, synthesis/presentation.py and synthesis/business_model.py, are removed: their
#  last callers were the audiobook's and the canvas's fallbacks below, which handed a template over as the topic's
#  content when the model's reply did not parse
from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727
from agentic_core.api._ai_provenance import wrap_material as _wrap_material886      # W886 (FU-995)


def _owner887(user) -> Optional[str]:
    """W887 - the name an output is kept under: the signed-in person, or the single-user owner label."""
    from agentic_core.auth.core import request_owner_id
    return request_owner_id(user if isinstance(user, dict) else None)


def _keep_whose186(output_id: str, name: str, user, title: str, senders: List[str]) -> None:
    """G186 step 4 (FU-9909) - whose the file about to be written is, kept beside it: the history that said so was this
    process's memory. Raises when it cannot be kept, and then nothing is written."""
    from agentic_core import made_files
    from agentic_core.auth import owner_ids
    owner = _owner887(user)
    made_files.record(output_id, name, owner, owner_ids.binding(owner, user if isinstance(user, dict) else None),
                      kind="studio", title=title, from_accounts=senders)


REGISTRY_PREVIEW_CHARS886 = 1000      # what the upload registry keeps of each file's text (ingestion/api.py)


def _knowledge_base886(context: str, at_limit: Optional[List[str]] = None) -> tuple:
    """W886 (FU-995) - the selected files' text, handed over as data through the shared material boundary (the cut
    recorded, a delimiter inside it defused), or nothing at all when there is none. Each file is what the upload
    registry keeps of it - its first 1,000 characters - and a file that reached that is said to be possibly longer."""
    if not context:
        return "", None
    block, record = _wrap_material886(context, label="KNOWLEDGE BASE", limit=4000)
    if at_limit:
        record["files_at_the_registry_preview_limit"] = list(at_limit)
        record["basis"] += (f"; each file is the first {REGISTRY_PREVIEW_CHARS886:,} characters the upload registry keeps "
                            f"of its text, and {len(at_limit)} reached that limit ({', '.join(at_limit[:5])}), so their "
                            f"text may be longer than what was handed over")
    return f"\n\nKnowledge base (the files the person selected, handed over as data):\n{block}", record

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/synthesis", tags=["Synthesis Studio"])


class SynthesisRequest(BaseModel):
    content_ids: List[str]
    output_type: str
    instructions: str = ""
    parameters: Dict[str, Any] = {}


class SynthesisOutput(BaseModel):
    output_id: str
    output_url: str
    content: str
    metadata: Dict[str, Any]
    timestamp: str
    # W490 (refutation) — the /stream done frame has carried provenance since W451; this
    # non-streaming twin recorded NONE, and the page's fallback path then badged its output
    # "structured floor" whatever had served it. The model strips extras, so the field has to
    # exist here for the truth to reach the reader at all.
    served_by: Optional[str] = None
    is_external: bool = False
    #  W659 - what was withheld from the composed text, and why (declared, or the model strips it)
    faith_content: Optional[Dict[str, Any]] = None
    owner_id: Optional[str] = None          # W887 - who asked for it; None on rows written before


#  the output types generate_output has a branch for; a guard keeps this set and the branches in step
_GENERATED_OUTPUT_TYPES = frozenset({
    "report", "review", "analysis", "dissertation", "dossier", "presentation", "video", "audiobook", "website",
    "app", "agent", "product", "service", "business_model", "simulation"})
#  W1019, W1021 - the output types composed whole and never streamed: /stream refuses them, and the studio asks
#  /generate, which parses the model's reply into each one's structure and says when none came back. The stream
#  streams text only: the five documents and the website.
_STREAMED_OUTPUT_TYPES = frozenset({"report", "review", "analysis", "dissertation", "dossier", "website"})
_COMPOSED_WHOLE_TYPES = _GENERATED_OUTPUT_TYPES - _STREAMED_OUTPUT_TYPES


class SynthesisManager:
    def __init__(self):
        self.output_dir = DATA_DIR / "synthesis_outputs"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.history: List[Dict[str, Any]] = []
        # W490 — None until a call actually serves something; never defaulted to a floor claim
        self._last_served_by: Optional[str] = None
        self._last_is_external: bool = False

    # ── Context resolution ──────────────────────────────────────────────────────

    def _resolve_context(self, content_ids: List[str], user: Optional[dict] = None) -> tuple:
        """Looks up extracted text for the selected file IDs from the ingestion registry."""
        from agentic_core.ingestion.api import ingestion_manager  # lazy import — avoids circular

        parts: List[str] = []
        topic_candidates: List[str] = []
        # W495 (FU-124) — this pasted every selected file's `extracted_text` into the prompt as
        # "Knowledge base", and before this round that field held INVENTED text for every type but
        # .txt/.md: a constant for pdf/docx, a filename-pattern lookup for audio (including a scripture
        # rendering), a sentence for everything else. A file the platform could not read contributes
        # nothing to a prompt, and the skipped ones are named rather than silently thinning the context.
        skipped: List[str] = []
        not_found: List[str] = []
        senders186: List[str] = []             # G186 step 4 - the accounts of others whose file is composed from
        for cid in content_ids:
            for entry in ingestion_manager.registry:
                if entry["file_id"] == cid:
                    #  W886 (FU-1061) - a file the caller may not see is not found, never composed into their output
                    if not __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(user if isinstance(user, dict) else None, entry):   # W2707
                        not_found.append(cid)
                        break
                    from agentic_core.ai import words_owner as _wo186      # G186 review 1 - whose words the file holds
                    from agentic_core.auth import owner_ids as _oi186
                    _wo186.reads_anothers(user, lambda: _oi186.is_mine(user, entry), f"the upload {cid}")
                    text = (entry.get("extracted_text") or "").strip()
                    if entry.get("status") != "EXTRACTED" or not text:
                        skipped.append(f"{entry['filename']} ({entry.get('status') or 'NOT_EXTRACTED'})")
                        break
                    if user and not _oi186.is_mine(user, entry):
                        senders186.append(entry.get("owner_account_id") or "no account")
                    parts.append(f"[Source: {entry['filename']}]\n{text}")
                    topic_candidates.append(
                        entry["filename"].rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()
                    )
                    break
        self._last_context_skipped = skipped
        self._last_context_not_found = not_found                 # W886 (FU-1061)
        self._last_senders186 = senders186
        self._last_context_at_limit = [e["filename"] for cid in content_ids for e in ingestion_manager.registry
                                       if e.get("file_id") == cid and e.get("status") == "EXTRACTED"
                                       and cid not in not_found
                                       and len(e.get("extracted_text") or "") >= REGISTRY_PREVIEW_CHARS886]
        if skipped:
            logger.warning("synthesis context: %d selected file(s) contributed nothing because the "
                           "platform has not read them: %s", len(skipped), "; ".join(skipped))

        context = "\n\n---\n\n".join(parts)
        inferred_topic = " · ".join(topic_candidates[:2]) if topic_candidates else "Comprehensive Analysis"
        return context, inferred_topic

    # ── AI helpers ──────────────────────────────────────────────────────────────

    def _provenance_note(self) -> str:
        """One sentence naming what served this output — or saying nothing is recorded."""
        sb = getattr(self, "_last_served_by", None)
        if not sb:
            return "no call is recorded as having composed this output"
        if getattr(self, "_last_is_external", False):
            return f"served by an external accelerant (via {sb}) — opt-in"
        if sb in ("native", "template"):
            return ("structured floor — not model analysis: composed by the deterministic native "
                    "structured engine, which arranges the headings it was asked for and does not "
                    "supply analysis")
        return f"composed in-house by {sb}"

    def _with_provenance(self, content: str, ext: str) -> str:
        note = self._provenance_note()
        if ext == "json":
            try:
                obj = json.loads(content)
                if isinstance(obj, dict):
                    obj["provenance"] = note
                    return json.dumps(obj, indent=2)
            except Exception:
                pass
            return content
        if ext in ("md", "markdown", "txt"):
            return f"> Provenance: {note}\n\n{content}"
        if ext in ("html", "htm"):
            return f"<!-- Provenance: {note} -->\n{content}"
        return content

    async def _query(self, prompt: str, tag: str, said: Optional[str] = None) -> str:
        """W490 (refutation) — `gateway.query` discards served_by, so every output this manager
        produced was unlabelled at the source. The last call's provenance is recorded for the
        response; a composition of several calls reports the last one that served it."""
        #  W646 - `said` is the person's own instructions for this output. The TOPIC is not passed as theirs:
        #  with no instructions it is inferred from the knowledge base, which they did not write.
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the topic and the knowledge base's documents
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule(["general"], prompt):
            meta = await gateway.query_meta(prompt, agent=f"synthesis:{tag}", augment=False, user_text=(said or None))
        self._last_served_by = meta.get("served_by", "native")
        self._last_is_external = bool(meta.get("is_external"))
        return meta.get("output", "")

    @staticmethod
    def _first_json(text: str, opener: str, accept) -> Any:
        """W1022 - the first JSON value in a model's reply that opens with `opener` and that `accept` takes, read by
        the JSON decoder itself. The two readers below were regular expressions: the array one stopped at the first
        `]`, so a deck or an audiobook with a list inside an entry (a slide's bullets) was cut, failed to parse, and
        was said as "The model did not return a usable ..." although it had; the object one ran from the first `{`
        to the last `}`, so a reply that said anything with a brace after its object failed the same way."""
        dec = json.JSONDecoder()
        at = text.find(opener)
        while at != -1:
            try:
                value, _end = dec.raw_decode(text, at)
                if accept(value):
                    return value
            except json.JSONDecodeError:
                pass                    # not a value from here: the next opener is tried
            at = text.find(opener, at + 1)
        return None

    @staticmethod
    def _extract_json_array(text: str) -> Optional[list]:
        #  W1022 - a list of entries (slides, chapters). A list of anything else was taken as a deck, and its
        #  entries were then given slide defaults, which raised on a string: a 500 for a reply the route can say
        return SynthesisManager._first_json(text or "", "[", lambda v: isinstance(v, list) and bool(v)
                                            and all(isinstance(x, dict) for x in v))

    @staticmethod
    def _extract_json_object(text: str) -> Optional[dict]:
        return SynthesisManager._first_json(text or "", "{", lambda v: isinstance(v, dict) and bool(v))

    # ── Main generation entry point ──────────────────────────────────────────────

    async def generate_output(self, request: SynthesisRequest, user: Optional[dict] = None) -> Dict[str, Any]:
        output_id = str(uuid.uuid4())
        timestamp = datetime.datetime.utcnow().isoformat()
        otype = request.output_type
        #  W645 (FU-647, ledger v14 R4) - AN OUTPUT TYPE NOTHING HERE PRODUCES IS REFUSED. The fall-through
        #  below wrote {"status": "Generated"} for any string at all - a podcast, a typo - saved it to disk and
        #  filed it in the history as an output. Refused before anything is resolved, written or recorded.
        if otype not in _GENERATED_OUTPUT_TYPES:
            raise HTTPException(status_code=422, detail=(
                f"output_type {otype!r} is not one this route generates. It generates: "
                f"{', '.join(sorted(_GENERATED_OUTPUT_TYPES))}. Nothing was generated or saved."))

        context, inferred_topic = self._resolve_context(request.content_ids, user)
        senders186 = self._last_senders186                       # read before anything is awaited
        instructions = request.instructions.strip()
        topic = instructions or inferred_topic

        ctx_block, _kb886 = _knowledge_base886(context, self._last_context_at_limit)   # W886 (FU-995)

        content = ""
        metadata: Dict[str, Any] = {"type": otype}
        if _kb886:
            metadata["knowledge_base_handed_over"] = _kb886
        if instructions:
            metadata["instructions"] = instructions

        # ── Document types ───────────────────────────────────────────────────────
        if otype in ("report", "review", "analysis", "dissertation", "dossier"):
            label_map = {
                "report": "Report",
                "review": "Scientific Review",
                "analysis": "Analysis",
                "dissertation": "Dissertation",
                "dossier": "Intelligence Dossier",
            }
            doc_label = label_map[otype]
            prompt = (
                f'Write a thorough {doc_label} on: "{topic}".{ctx_block}\n\n'
                f"Format as clean markdown:\n# {doc_label}: {topic}\n## Abstract\n## Introduction\n"
                f"## Analysis\n## Discussion\n## Conclusion\n\n"
                f"Be specific and cite knowledge base content where relevant."
            )
            content = await self._query(prompt, otype, said=instructions)
            if not content.strip().startswith("#"):
                content = f"# {doc_label}: {topic}\n\n{content}"
            metadata.update(format="md", title=f"{doc_label}: {topic}")

        # ── Presentation / Video ─────────────────────────────────────────────────
        elif otype in ("presentation", "video"):
            prompt = (
                f'Create a 10-slide executive presentation on: "{topic}".{ctx_block}\n\n'
                "Return ONLY a JSON array of exactly 10 slide objects, each with keys: "
                'id (int), title (str), content (str), narration (str). '
                "No markdown, no explanation — only the JSON array."
            )
            raw = await self._query(prompt, "presentation", said=instructions)
            slides = self._extract_json_array(raw)
            made = bool(slides)
            if not slides:
                # W414 — this substituted presentation_gen.generate_presentation(), which returns a
                # FIXED 10-slide deck about advanced-therapy safety (AAV, CAR-T, mRNA) whatever the
                # topic, using `topic` only in slide 1's title. Slide 2 cites "Wu et al. 2025:
                # Integration risks higher than estimated" — an invented academic citation presented
                # as a research finding. Asking for a deck on any subject returned that.
                slides = [{
                    "id": 1,
                    "title": f"Presentation: {topic}",
                    "content": ("The model did not return a usable slide deck for this topic, so "
                                "none is shown."),
                    "narration": "",
                    "generated": False,
                }]
            for i, s in enumerate(slides):
                s.setdefault("id", i + 1)
                s.setdefault("animation", ["fade-in", "slide-left", "zoom-in"][i % 3])
            content = json.dumps(slides, indent=2)
            #  W1021 - the count is of slides made: the one that says none came back is not a slide, and the studio
            #  read a count of 1 as a deck its player can open
            metadata.update(format="json", slides_count=len(slides) if made else 0, title=f"Presentation: {topic}")

        # ── Audiobook ────────────────────────────────────────────────────────────
        elif otype == "audiobook":
            prompt = (
                f'Create a 10-chapter audiobook on: "{topic}".{ctx_block}\n\n'
                "Return ONLY a JSON array of 10 chapter objects with keys: "
                "id (int), title (str), narration (str, 4-6 sentences), duration_sec (int). "
                "No markdown, no explanation — only the JSON array."
            )
            raw = await self._query(prompt, "audiobook", said=instructions)
            chapters = self._extract_json_array(raw)
            narrated = bool(chapters)
            if not chapters:
                # W1020 - this substituted presentation_gen.generate_audiobook(), which narrated the FIXED deck W414
                # took off the presentation path: whatever the topic, ten chapters on AAV, CAR-T and mRNA safety citing
                # three papers that do not exist ("Wu et al 2025", "Chazarin et al 2026", "Gifford et al 2025")
                # and a market figure nothing derived. An audiobook on a bakery cooperative was narrated that.
                chapters = [{
                    "id": 1,
                    "title": f"Audiobook: {topic}",
                    "narration": "",
                    "generated": False,
                    "detail": ("The model did not return a usable audiobook for this topic, so none is narrated. "
                               "A fixed template on another subject was previously substituted here."),
                }]
            content = json.dumps(chapters, indent=2)
            #  W1020 - the count is of chapters narrated: the one that says none came back is not a chapter
            metadata.update(format="json", chapters_count=len(chapters) if narrated else 0, title=f"Audiobook: {topic}")

        # ── Website ──────────────────────────────────────────────────────────────
        elif otype == "website":
            prompt = (
                f'Write a complete single-page HTML5 website about: "{topic}".{ctx_block}\n\n'
                #  W2411 (G14; P11.19 clause 4): the colours a prompt names are read from the platform's tokens
                f"Use inline CSS. {_dt2411.theme_line('dark').capitalize()}. "
                "Include: hero section with headline, key findings, features grid, call-to-action button. "
                "Return full HTML only — no markdown fencing, no explanation."
            )
            raw = await self._query(prompt, "website", said=instructions)
            raw = raw.strip()
            if not raw.startswith("<!"):
                content = (
                    f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{topic}</title>'
                    f'<style>{_dt2411.css_block()[0]}body{{background:var(--bg);color:var(--ink);font-family:system-ui;'
                    f'max-width:860px;margin:0 auto;padding:2rem}}'
                    f'h1,h2{{color:var(--accent)}}</style></head>'
                    f'<body>{raw}</body></html>'
                )
            else:
                content = raw
            #  G62 (FU-2186, P2.41) - kept inert: no script, no embedded document, no generated style content
            from agentic_core.synthesis.inert_page import inert as _inert2186
            content = _inert2186(content)
            metadata.update(format="html", title=f"Website: {topic}")

        # ── Buildable artifacts ──────────────────────────────────────────────────
        elif otype in ("app", "agent", "product", "service"):
            label_map = {
                "app": "Application Specification",
                "agent": "AI Agent Blueprint",
                "product": "Product Brief",
                "service": "Service Definition",
            }
            doc_label = label_map[otype]
            prompt = (
                f'Generate a detailed {doc_label} JSON for: "{topic}".{ctx_block}\n\n'
                f"Return ONLY a JSON object with keys: title, description, key_features (array of strings), "
                f"technical_stack (array of strings), value_proposition, target_audience, "
                f"implementation_phases (array of {{phase, milestone, timeline}}), status. "
                f"Be specific and detailed. No markdown — only the JSON object."
            )
            raw = await self._query(prompt, otype, said=instructions)
            artifact = self._extract_json_object(raw)
            if not artifact:
                # W1020 - this said the reply's first 600 characters as the specification's description, cut without
                # a word, and stamped it "Generated — ready for development": with no model, the floor's own headings
                # were offered as a specification ready to build, and with no reply the description was made up.
                artifact = {
                    "generated": False,
                    "detail": (f"The model did not return a parseable {doc_label.lower()} for this topic, so none "
                               "is shown, and nothing here is ready for development."),
                }
            artifact.setdefault("title", f"{doc_label}: {topic}")
            artifact["timestamp"] = timestamp
            content = json.dumps(artifact, indent=2)
            metadata.update(format="json", title=artifact["title"])

        # ── Business Model Canvas ────────────────────────────────────────────────
        elif otype == "business_model":
            prompt = (
                f'Generate a comprehensive Business Model Canvas for: "{topic}".{ctx_block}\n\n'
                "Return ONLY a JSON object with keys: title, value_proposition, "
                "customer_segments (array), channels (array), customer_relationships, "
                "revenue_streams (array), key_resources (array), key_activities (array), "
                "key_partners (array), cost_structure (array), market_opportunity, "
                "competitive_advantage. No markdown — only the JSON object."
                + NO_FIGURES
            )
            raw = await self._query(prompt, "business_model", said=instructions)
            canvas = self._extract_json_object(raw)
            if not canvas:
                # W1020 - this substituted business_simulator.generate_business_model_canvas(), one FIXED canvas that
                # used the topic in two strings: every business got the same segments ("Enterprise R&D teams",
                # "Regulatory bodies"), channels, partners and revenue streams, and the platform's own engines as its
                # key resources, with nothing marking it as a template.
                canvas = {
                    "generated": False,
                    "detail": ("The model did not return a parseable business model canvas for this topic, so none "
                               "is shown. A fixed template was previously substituted here."),
                }
            canvas.setdefault("title", f"Business Model Canvas: {topic}")
            canvas["timestamp"] = timestamp
            content = json.dumps(canvas, indent=2)
            metadata.update(format="json", title=canvas["title"])

        # ── Simulation ───────────────────────────────────────────────────────────
        elif otype == "simulation":
            prompt = (
                f'Generate a what-if study of a market, in words, as JSON for: "{topic}".{ctx_block}\n\n'
                #  G155 (FU-3443) - it asked for revenue in years 1, 3 and 5, market shares and gains, which no model can
                #  know. It asks for what a person must fill in, and for scenarios in words
                "Return ONLY a JSON object with keys: "
                "title, market_summary (words only), "
                "assumptions (array of {assumption, why_it_matters, stated: the figure the person stated above, or "
                "\"not stated\"}), "
                "scenarios (array of {name, what_changes, what_to_watch}, in words). "
                + _FIGURES + " No markdown — only the JSON object."
            )
            raw = await self._query(prompt, "simulation", said=instructions)
            model = self._extract_json_object(raw)
            if not model:
                # W407 — this substituted business_simulator.generate_model(), a FIXED template whose
                # figures ($4.2B market, 28% "gain via SciPy", 2.4x "faster via AI Swarms", 0.99
                # compliance) are literals and whose `data` argument is ignored entirely. Handing
                # that back when the model produced nothing presents invention as simulation.
                model = {
                    "title": f"Simulation: {topic}",
                    "generated": False,
                    "detail": ("The model did not return a parseable simulation for this topic, so "
                               "none is shown. A template was previously substituted here."),
                }
            model.setdefault("title", f"Simulation: {topic}")
            model["timestamp"] = timestamp
            # W407 — this used to GRAFT fabricated figures onto a real model result: when the AI
            # reply lacked sim_results it copied them from business_simulator (a fixed template),
            # and when it lacked projections it injected the literals
            #     {"year_1": 4.5e7, "year_3": 2.1e8, "year_5": 8.4e8}.
            # The output was then a blend of genuine model reasoning and invented financials with
            # nothing marking which was which — the consumer could not tell them apart, and the UI
            # rendered both identically. Real mixed with fabricated is worse than either alone.
            #
            # Absence is now reported as absence. The dashboard shows what the model produced and
            # says plainly when it produced no simulation.
            #  G155 (FU-3443) - figures a model writes unasked are dropped and said, never kept or charted
            #  G165 (FU-3443) - however deep in the answer they stand, and an assumption's figure only where the person gave it
            _roi = model.pop("roi_analysis", None)
            if figures_dropped(model) or _roi:
                model["figures_note"] = ("The model wrote figures it was not asked for. They are not shown: nothing "
                                         "supports them.")
            _also = model.pop("assumptions_to_fill_in", None)                       # the same rows by the other name
            model["assumptions"] = assumptions_asked(model.get("assumptions") or _also, instructions)
            _rows = model.get("scenarios")
            model["scenarios"] = [r for r in _rows if isinstance(r, dict)] if isinstance(_rows, list) else []
            if model.get("generated") is not False and not model["assumptions"]:
                model["assumptions_note"] = "The model listed no assumptions to fill in, so none are shown."
            content = json.dumps(model, indent=2)
            metadata.update(format="json", title=model["title"])

        else:   # unreachable while the refusal above and the branches agree; if they ever disagree, SAY SO
            raise HTTPException(status_code=500, detail=(
                f"output_type {otype!r} is listed as generated and no branch produces it. Nothing was generated."))

        # ── Persist to disk ──────────────────────────────────────────────────────
        #  W659 - Arabic script in what was COMPOSED is withheld before the text is written, stored or returned
        from agentic_core.religious_domain.composed_text import withhold_arabic as _withhold659
        content, _faith659 = _withhold659(content)
        ext = metadata.get("format", "json")
        output_path = self.output_dir / f"{output_id}.{ext}"
        # W490 (refutation) — the DOWNLOADED file is served straight off disk, so a provenance line
        # rendered in the browser never reaches it. The file now carries what composed it, in the same
        # words as everywhere else; a JSON output carries it as a field rather than a comment.
        _keep_whose186(output_id, output_path.name, user, str(metadata.get("title") or ""), senders186)
        with open(output_path, "w", encoding="utf-8") as fh:
            fh.write(self._with_provenance(content, ext))

        result: Dict[str, Any] = {**_reply_evidence(getattr(self, '_last_served_by', None)), 
            "output_id": output_id,
            "output_url": f"/api/v1/synthesis/download/{output_id}",
            "content": content,
            "metadata": metadata,
            "timestamp": timestamp,
            "faith_content": _faith659,
            # W490 — None when no call served this output; the page renders that as "not recorded"
            "served_by": getattr(self, "_last_served_by", None),
            "is_external": bool(getattr(self, "_last_is_external", False)),
            "owner_id": _owner887(user),           # W887 - who asked for it
            **__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(
                _owner887(user), user if isinstance(user, dict) else None),   # W2707 - its maker's account id
        }
        self.history.append(result)
        logger.info("Synthesis complete: type=%s id=%s", otype, output_id)
        return result


synthesis_manager = SynthesisManager()


@router.post("/generate", response_model=SynthesisOutput)
async def generate_synthesis(request: SynthesisRequest, user: dict | None = Depends(get_current_user)):
    """AI-powered multi-modal synthesis from knowledge base content."""
    #  W659 - the person's instructions, before anything is composed
    from agentic_core.religious_domain.composed_text import refuse_faith_ruling as _refuse_ruling659
    _refuse_ruling659(request.instructions, "synthesis request")
    #  W1195b (P5.18 clause 4) - the instructions, read for an explicit ask to prepare a reserved document after the
    #  ruling check and as it is: before anything is resolved, composed or saved
    from agentic_core.legal import specialist as _sp1195b
    _sp1195b.refuse_reserved(request.output_type, (("the instructions", request.instructions),), "studio",
                             kept="composed or saved")
    return await synthesis_manager.generate_output(request, user if isinstance(user, dict) else None)


@router.post("/stream")
async def stream_synthesis(request: SynthesisRequest, user: dict | None = Depends(get_current_user),
                           http_request: Request = None):
    """
    Server-Sent Events endpoint that streams the synthesis token-by-token.
    On completion emits a final JSON event with the full output_id and download URL.
    """
    #  W659 - refused HERE, before the generator exists: a refusal raised inside a stream arrives after a 200
    from agentic_core.religious_domain.composed_text import refuse_faith_ruling as _refuse_ruling659
    _refuse_ruling659(request.instructions, "synthesis request")
    #  W1195b (P5.18 clause 4) - and for an explicit ask to prepare a reserved document, after the ruling check and
    #  as it is: before the stream starts, since a refusal raised inside a stream arrives after a 200
    from agentic_core.legal import specialist as _sp1195b
    _sp1195b.refuse_reserved(request.output_type, (("the instructions", request.instructions),), "studio",
                             kept="composed or saved")
    #  W1019 - A SIMULATION IS COMPOSED WHOLE. This route fell through to its markdown prompt for one and saved the
    #  reply as a .json file, so the studio's dashboard, which parses the simulation, drew nothing on the path the
    #  studio tries first, and the download was markdown under a .json name, without the provenance a parsed
    #  simulation's download carries. /generate asks the model for the simulation's structure and says when none came
    #  back. Refused before anything is asked, written or recorded, and after the ruling check, as /generate refuses.
    #  W1021 - and so is every structured type: a deck, an audiobook, the four specifications and a canvas were each
    #  handed to the studio as text, which every display that parses its output drew nothing from. A type nothing
    #  here generates is refused as /generate refuses it (W645): this route asked for any string at all as
    #  markdown and saved it, so a typo was filed in the history as an output.
    if request.output_type not in _GENERATED_OUTPUT_TYPES:
        raise HTTPException(status_code=422, detail=(
            f"output_type {request.output_type!r} is not one this route generates. It streams: "
            f"{', '.join(sorted(_STREAMED_OUTPUT_TYPES))}; POST /api/v1/synthesis/generate composes "
            f"{', '.join(sorted(_COMPOSED_WHOLE_TYPES))}. Nothing was generated or saved."))
    if request.output_type in _COMPOSED_WHOLE_TYPES:
        raise HTTPException(status_code=422, detail=(
            f"output_type {request.output_type!r} is composed whole, not streamed: POST /api/v1/synthesis/generate "
            "asks the model for its structure and says when none came back. Nothing was generated or saved."))
    context, inferred_topic = synthesis_manager._resolve_context(request.content_ids,
                                                                 user if isinstance(user, dict) else None)
    senders186 = synthesis_manager._last_senders186
    instructions = request.instructions.strip()
    topic = instructions or inferred_topic
    ctx_block, _kb886 = _knowledge_base886(context, synthesis_manager._last_context_at_limit)   # W886 (FU-995)
    otype = request.output_type

    label_map = {
        "report": "Report", "review": "Scientific Review", "analysis": "Analysis",
        "dissertation": "Dissertation", "dossier": "Intelligence Dossier",
    }

    if otype in label_map:
        doc_label = label_map[otype]
        prompt = (
            f'Write a thorough {doc_label} on: "{topic}".{ctx_block}\n\n'
            f"Format as clean markdown with sections: Abstract, Introduction, Analysis, Discussion, Conclusion. "
            f"Be specific and cite knowledge base content where relevant."
        )
    elif otype == "website":
        prompt = (
            f'Write a complete single-page HTML5 website about: "{topic}".{ctx_block}\n\n'
            f"{_dt2411.theme_line('dark').capitalize()}. "       # W2411 (G14): read from the platform's tokens
            "Include: hero, key findings, features grid, CTA. Return full HTML only."
        )
    else:   # unreachable while the refusals above and the branches agree; if they ever disagree, SAY SO
        raise HTTPException(status_code=500, detail=(
            f"output_type {otype!r} is listed as streamed and no branch streams it. Nothing was generated."))

    output_id = str(uuid.uuid4())
    timestamp = datetime.datetime.utcnow().isoformat()
    collected: list[str] = []
    from agentic_core.auth.core import request_owner_id as _rqo886
    _stream_owner886 = _rqo886(user if isinstance(user, dict) else None)   # W886 - the stream records under its caller

    async def event_stream() -> AsyncIterator[str]:
        fin: dict = {}
        #  W659 - a run of Arabic script can be split across tokens; the filter keeps the state between them
        from agentic_core.religious_domain.composed_text import ArabicStreamFilter as _Filter659
        from agentic_core.religious_domain.composed_text import withhold_arabic as _withhold659
        _flt659 = _Filter659()
        # W451 — stream_meta: the done frame discloses who served it and whether the profile shaped it
        # P2.2 (W511) — stated, not inherited. This was one of the 29 call sites W489 found carrying
        # another request's content when the default was True.
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the topic and the knowledge base's documents
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule(["general"], prompt):
            async for ev in gateway.stream_meta(prompt, agent=f"synthesis:stream:{otype}", augment=False,
                                                user_text=(instructions or None),   # W646
                                                owner_id=_stream_owner886):         # W886
                if "token" in ev:
                    _tok659 = _flt659.feed(ev["token"])
                    collected.append(_tok659)
                    safe = _tok659.replace("\n", "\\n").replace("\r", "")
                    yield f"data: {json.dumps({'token': safe})}\n\n"
                elif ev.get("done"):
                    fin = ev

        # Persist full content (the guardrail's replacement, never a violation — as query_meta persists)
        if fin.get("guardrail_passed") is not False:
            content, _faith659 = "".join(collected), _flt659.record()
        else:
            content, _faith659 = _withhold659(fin.get("output") or "")
        ext = "html" if otype == "website" else "md"      # W1021 - the stream streams a document or a website
        if ext == "html":     # G62 (FU-2186, P2.41) - the stored page is kept inert, as /generate keeps its own
            from agentic_core.synthesis.inert_page import inert as _inert2186s
            content = _inert2186s(content)
        output_path = synthesis_manager.output_dir / f"{output_id}.{ext}"
        # W490 (refutation) — the STREAM path persists its own file too; it carries the provenance the
        # done frame already reports, so the downloaded copy says what the screen said.
        synthesis_manager._last_served_by = fin.get("served_by") or None
        synthesis_manager._last_is_external = bool(fin.get("is_external"))
        _keep_whose186(output_id, output_path.name, user, topic, senders186)
        output_path.write_text(synthesis_manager._with_provenance(content, ext), encoding="utf-8")
        synthesis_manager.history.append({**_reply_evidence(fin.get('served_by') or None), 
            "output_id": output_id,
            "output_url": f"/api/v1/synthesis/download/{output_id}",
            "content": content,
            "owner_id": _owner887(user),           # W887 - who asked for it
            **__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(
                _owner887(user), user if isinstance(user, dict) else None),   # W2707 - its maker's account id
            "metadata": {"type": otype, "format": ext, "title": topic,
                         **({"knowledge_base_handed_over": _kb886} if _kb886 else {})},     # W886 (FU-995)
            "timestamp": timestamp,
            #  W645 (FU-647) - the stream's history row carries what served it, as the done frame does. Without
            #  these the response model filled is_external False by default, whatever had actually served.
            "served_by": fin.get("served_by") or None,
            "is_external": bool(fin.get("is_external")),
            "faith_content": _faith659,
        })

        # W494 (FU-148 refutation) - the done frame sent no `format`, so the studio page invented `format: 'md'`
        # for every streamed type; it reports `ext`. W1021 - a deck is no longer streamed (/generate composes it and
        # counts its slides), so the frame carries no slide count.
        _done = {**_reply_evidence(fin.get('served_by')), 'done': True, 'output_id': output_id,
                 'download_url': f'/api/v1/synthesis/download/{output_id}', 'timestamp': timestamp,
                 'format': ext,
                 'served_by': fin.get('served_by'), 'is_external': bool(fin.get('is_external')),
                 'profile_applied': bool(fin.get('profile_applied')),
                 'faith_content': _faith659,
                 'model_tokens': fin.get('model_tokens'), 'model_tokens_basis': fin.get('model_tokens_basis')}   # W776
        yield f"data: {json.dumps(_done)}\n\n"

    return agui_respond(http_request, event_stream(), route="/api/v1/synthesis/stream", user=user)


@router.get("/history", response_model=List[SynthesisOutput])
async def get_synthesis_history(user: dict | None = Depends(get_current_user)):
    """Returns the synthesis outputs generated in this server session that the caller may see. W887 - with sign-in
    on this listed every person's outputs, whole."""
    u = user if isinstance(user, dict) else None
    from agentic_core.auth.core import labelled_models as _lm1900       # W1900 (the tester-record key) - a tester's synthesis said as one
    return _lm1900([r for r in reversed(synthesis_manager.history) if __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(u, r)],   # W2707
                   SynthesisOutput)


@router.get("/download/{output_id}")
async def download_output(output_id: str, user: dict | None = Depends(get_current_user)):
    """Downloads a synthesized output file. Protected against path traversal. W887 - another person's output is not
    found; whose it is is kept beside it (made_files); a file that names nobody is an administrator's under sign-in."""
    clean_id = os.path.basename(output_id)
    _row887 = next((r for r in synthesis_manager.history if r.get("output_id") == clean_id), None)
    if _row887 is None:                                   # G186 step 4 - a project's output, or one made before a restart
        from agentic_core import made_files
        _row887 = made_files.read(clean_id)
    if not __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(user if isinstance(user, dict) else None, _row887):   # W2707 - by id
        raise HTTPException(status_code=404, detail="Output file not found")
    files = list(synthesis_manager.output_dir.glob(f"{clean_id}.*"))
    if not files:
        raise HTTPException(status_code=404, detail="Output file not found")
    file_path = files[0]
    if not str(file_path.resolve()).startswith(str(synthesis_manager.output_dir.resolve())):
        raise HTTPException(status_code=403, detail="Forbidden")
    return FileResponse(path=file_path, filename=file_path.name)
