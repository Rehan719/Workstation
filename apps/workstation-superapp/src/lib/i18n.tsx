import { silenceIsRight } from '../components/ReadFailures';   // W961 (FU-1181)
import { useCallback, useEffect, useState } from 'react';
import { getPrefs } from './userPrefs';
//  G48 (W1904, P6.2 clause 5) - the Bahasa dictionary: strings people translated and a named reviewer approved through the
//  volunteer translator workflow (agentic_core/religious_domain/translations.py), exported by the Owner's command into
//  this file. No model translates any of it, and no sacred text is in it (X10). Coverage: docs/LOCALE_COVERAGE.json.
import msStrings from '../locales/ms.json';

// E7 (full-UI i18n, increment 1) — a lightweight, dependency-free translation layer. Strings are keyed;
// each language provides what it has, and ANYTHING missing falls back to English (honest: partial coverage
// degrades gracefully to English, never to a blank or a key). The active language follows the user's
// preference (userPrefs.language, BCP-47 → base code). RTL languages flip text direction.
//
// Translations below are for short, standard UI chrome (front door + section headers). Product/proper
// nouns are intentionally kept in English. Coverage is rolled out incrementally surface-by-surface.

type Dict = Record<string, string>;

const RTL = new Set(['ar', 'ur', 'fa', 'he']);
export const baseLang = (code?: string) => (code || 'en').split('-')[0].toLowerCase();
export const isRTL = (code?: string) => RTL.has(baseLang(code));

const en: Dict = {
  'home.eyebrow': 'Workstation IDBO · Command Center',
  //  P3.6 clause (1) — one key per surface the item names, so DomainTool, Settings and the avatar
  //  genuinely READ a translation rather than the helper merely existing.
  'settings.title': 'System Settings',
  'tool.result': 'Result',
  'avatar.attachImage': 'Attach image',
  'dialog.close': 'Close',   // W2405 (P11.9) - the shared Dialog's close control
  'home.title.concept': 'Concept',
  'home.title.commercialisation': 'Commercialisation',
  'home.welcome': 'Welcome',
  'home.intro': 'AI-mediated, on Workstation’s own native AI.',
  'home.intro.work': 'Work in your domain now',
  'home.intro.or': 'or',
  'home.intro.build': 'build a living enterprise',
  'home.intro.tail': 'that runs itself.',
  'home.searchMesh': 'Search Mesh',
  'home.consultCEO': 'Consult CEO',
  'home.journey1.eyebrow': 'Offering 1 · Work now',
  'home.journey1.title': 'Work in a Domain',
  'home.journey1.cta': 'Open Domains',
  'home.journey2.eyebrow': 'Offering 2 · Build an enterprise',
  'home.journey2.title': 'Concept → Commercialisation',
  'home.journey2.cta': 'Start a Genesis',
  'home.platform': 'The Platform',
  'home.recent': 'Continue · Recent work',
  'home.myWork': 'My Work',
  'home.organism': 'Living Organism',
  'home.openOrganism': 'Open Organism',
  //  G48 (W1902, W1910) - the administrator's moderation queue and counts
  'moderation.title': 'Moderation queue',
  'moderation.empty': 'No case or appeal waits for you.',
  'moderation.decide': 'Decide',
  'counts.title': 'Counts',
  'counts.tooFew': 'too few to show',
};

const ar: Dict = {
  // W373 — the 30 keys that were still falling back to English (mostly navigation,
  // shown on every screen). Product nouns (VSB, Genesis, CoE) stay untranslated.
  'home.whatItIs': 'ما هذا',
  'nav.home-facet': 'الرئيسية',
  'nav.work-facet': 'العمل في مجال',
  'nav.build-facet': 'بناء مؤسسة',
  'nav.platform-facet': 'المنصة',
  'nav.gov-facet': 'الحوكمة والثقة',
  'nav.system-facet': 'النظام',
  'nav.ai-tools': 'أدوات الذكاء الاصطناعي',
  'nav.qep': 'منصة القرآن',
  'nav.genesis': 'رحلة التكوين',
  'nav.vsb': 'استوديو إنشاء VSB',
  'nav.vsb-cockpit': 'قمرة قيادة VSB',
  'nav.business-plan': 'خطة العمل',
  'nav.management': 'أنظمة الإدارة',
  'nav.economy': 'الاقتصاد',
  'nav.native-ai': 'الذكاء الاصطناعي الداخلي',
  'nav.ceo': 'المنظمة الحية',
  'nav.resource-fabric': 'نسيج الموارد',
  'nav.reactor-studio': 'استوديو المفاعل',
  'nav.bto': 'التصنيع حسب الطلب',
  'nav.digital-twins': 'التوائم الرقمية',
  'nav.transformation': 'التحول',
  'nav.sovereign-evolution': 'التطور السيادي',
  'nav.governance-hub': 'مركز الحوكمة',
  'nav.change-control': 'ضبط التغيير',
  'nav.operations': 'التميز التشغيلي',
  'nav.coe': 'مركز التميز',
  'nav.creator': 'استوديو المبدع',
  'nav.contribute': 'المساهمة',
  'nav.admin': 'التحكم بالكيان',

  'home.eyebrow': 'وركستيشن IDBO · مركز القيادة',
  'settings.title': 'إعدادات النظام',
  'tool.result': 'النتيجة',
  'avatar.attachImage': 'إرفاق صورة',
  'dialog.close': 'إغلاق',
  'home.title.concept': 'الفكرة',
  'home.title.commercialisation': 'التسويق التجاري',
  'home.welcome': 'مرحباً',
  'home.intro': 'بوساطة الذكاء الاصطناعي، على الذكاء الاصطناعي الأصلي الخاص بوركستيشن.',
  'home.intro.work': 'اعمل في مجالك الآن',
  'home.intro.or': 'أو',
  'home.intro.build': 'ابنِ مؤسسة حية',
  'home.intro.tail': 'تدير نفسها بنفسها.',
  'home.searchMesh': 'بحث في الشبكة',
  'home.consultCEO': 'استشر الرئيس التنفيذي',
  'home.journey1.eyebrow': 'العرض 1 · اعمل الآن',
  'home.journey1.title': 'اعمل في مجال',
  'home.journey1.cta': 'افتح المجالات',
  'home.journey2.eyebrow': 'العرض 2 · ابنِ مؤسسة',
  'home.journey2.title': 'الفكرة ← التسويق التجاري',
  'home.journey2.cta': 'ابدأ رحلة جينيسيس',
  'home.platform': 'المنصّة',
  'home.recent': 'تابع · أعمالك الأخيرة',
  'home.myWork': 'أعمالي',
  'home.organism': 'الكائن الحي',
  'home.openOrganism': 'افتح الكائن الحي',
  'navsec.home-facet': 'الرئيسية', 'navsec.domains-facet': 'المجالات', 'navsec.vsb-facet': 'مؤسسات VSB',
  'navsec.econ-facet': 'التحوّل والاقتصاد', 'navsec.gov-facet': 'الحوكمة والثقة', 'navsec.dev-facet': 'المطوّر والنظام',
  'navsec.work-facet': 'العمل في مجال', 'navsec.build-facet': 'بناء مؤسسة', 'navsec.platform-facet': 'المنصّة', 'navsec.system-facet': 'النظام',
  'nav.dashboard': 'لوحة التحكم', 'nav.my-work': 'أعمالي', 'nav.organism': 'الكائن الحي', 'nav.projects': 'المشاريع',
  'nav.marketplace': 'السوق', 'nav.wallet': 'المحفظة', 'nav.deliverables': 'المُخرجات', 'nav.compliance': 'الامتثال',
  'nav.constitution': 'الدستور', 'nav.settings': 'الإعدادات', 'nav.domains': 'نظرة عامة',
  'nav.religion': 'الدين', 'nav.science': 'العلوم', 'nav.education': 'التعليم', 'nav.law': 'القانون', 'nav.care': 'الرعاية', 'nav.employment': 'التوظيف',
  'domains.eyebrow': 'وركستيشن IDBO · العرض 1', 'domains.title': 'المجالات',
  'domains.intro.lead': 'أدوات وموارد خاصة بالمجال بوساطة الذكاء الاصطناعي',
  'domains.off1.tag': 'العرض 1 · أنت هنا', 'domains.off1.title': 'اعمل الآن بأدوات المجال',
  'domains.off2.tag': 'العرض 2', 'domains.off2.title': 'أنشئ مؤسسة حية',
  'domains.six': 'المجالات الستة', 'domains.browseAll': 'تصفّح كل', 'domains.tools': 'أدوات', 'domains.open': 'افتح',
};

const fr: Dict = {
  // W373 — the 30 keys that were still falling back to English (mostly navigation,
  // shown on every screen). Product nouns (VSB, Genesis, CoE) stay untranslated.
  'home.whatItIs': 'Qu\'est-ce que c\'est',
  'nav.home-facet': 'Accueil',
  'nav.work-facet': 'Travailler dans un domaine',
  'nav.build-facet': 'Créer une entreprise',
  'nav.platform-facet': 'La plateforme',
  'nav.gov-facet': 'Gouvernance et confiance',
  'nav.system-facet': 'Système',
  'nav.ai-tools': 'Outils IA',
  'nav.qep': 'Plateforme Coran',
  'nav.genesis': 'Parcours Genesis',
  'nav.vsb': 'Studio de création VSB',
  'nav.vsb-cockpit': 'Cockpit VSB',
  'nav.business-plan': 'Plan d\'affaires',
  'nav.management': 'Systèmes de gestion',
  'nav.economy': 'Économie',
  'nav.native-ai': 'IA interne',
  'nav.ceo': 'Organisation vivante',
  'nav.resource-fabric': 'Tissu de ressources',
  'nav.reactor-studio': 'Studio réacteur',
  'nav.bto': 'Fabrication à la demande',
  'nav.digital-twins': 'Jumeaux numériques',
  'nav.transformation': 'Transformation',
  'nav.sovereign-evolution': 'Évolution souveraine',
  'nav.governance-hub': 'Pôle de gouvernance',
  'nav.change-control': 'Contrôle des changements',
  'nav.operations': 'Excellence opérationnelle',
  'nav.coe': 'Centre d\'excellence',
  'nav.creator': 'Studio créateur',
  'nav.contribute': 'Contribuer',
  'nav.admin': 'Contrôle de l\'entité',

  'home.eyebrow': 'Workstation IDBO · Centre de Commande',
  'settings.title': 'Paramètres système',
  'tool.result': 'Résultat',
  'avatar.attachImage': 'Joindre une image',
  'dialog.close': 'Fermer',
  'home.title.concept': 'Concept',
  'home.title.commercialisation': 'Commercialisation',
  'home.welcome': 'Bienvenue',
  'home.intro': 'Médié par l’IA, sur l’IA native de Workstation.',
  'home.intro.work': 'Travaillez dans votre domaine maintenant',
  'home.intro.or': 'ou',
  'home.intro.build': 'créez une entreprise vivante',
  'home.intro.tail': 'qui se gère elle-même.',
  'home.searchMesh': 'Rechercher',
  'home.consultCEO': 'Consulter le PDG',
  'home.journey1.eyebrow': 'Offre 1 · Travaillez maintenant',
  'home.journey1.title': 'Travailler dans un Domaine',
  'home.journey1.cta': 'Ouvrir les Domaines',
  'home.journey2.eyebrow': 'Offre 2 · Créez une entreprise',
  'home.journey2.title': 'Concept → Commercialisation',
  'home.journey2.cta': 'Démarrer un Genesis',
  'home.platform': 'La Plateforme',
  'home.recent': 'Continuer · Travaux récents',
  'home.myWork': 'Mon Travail',
  'home.organism': 'Organisme Vivant',
  'home.openOrganism': 'Ouvrir l’Organisme',
  // nav sections
  'navsec.home-facet': 'Accueil', 'navsec.domains-facet': 'Domaines', 'navsec.vsb-facet': 'Entreprises VSB',
  'navsec.econ-facet': 'Transformation & Économie', 'navsec.gov-facet': 'Gouvernance & Confiance', 'navsec.dev-facet': 'Développeur & Système',
  'navsec.work-facet': 'Travailler dans un domaine', 'navsec.build-facet': 'Créer une entreprise', 'navsec.platform-facet': 'Plateforme', 'navsec.system-facet': 'Système',
  // nav items (generic + domains; product names fall back to English)
  'nav.dashboard': 'Tableau de bord', 'nav.my-work': 'Mon Travail', 'nav.organism': 'Organisme', 'nav.projects': 'Projets',
  'nav.marketplace': 'Marché', 'nav.wallet': 'Portefeuille', 'nav.deliverables': 'Livrables', 'nav.compliance': 'Conformité',
  'nav.constitution': 'Constitution', 'nav.settings': 'Paramètres', 'nav.domains': 'Aperçu',
  'nav.religion': 'Religion', 'nav.science': 'Science', 'nav.education': 'Éducation', 'nav.law': 'Droit', 'nav.care': 'Soins', 'nav.employment': 'Emploi',
  // Domains hub
  'domains.eyebrow': 'Workstation IDBO · Offre 1', 'domains.title': 'Domaines',
  'domains.intro.lead': 'Outils & ressources spécifiques au domaine, médiés par l’IA',
  'domains.off1.tag': 'Offre 1 · Vous êtes ici', 'domains.off1.title': 'Travaillez maintenant avec les outils de domaine',
  'domains.off2.tag': 'Offre 2', 'domains.off2.title': 'Établir une entreprise vivante',
  'domains.six': 'Les six domaines', 'domains.browseAll': 'Parcourir les', 'domains.tools': 'outils', 'domains.open': 'Ouvrir',
};

const es: Dict = {
  // W373 — the 30 keys that were still falling back to English (mostly navigation,
  // shown on every screen). Product nouns (VSB, Genesis, CoE) stay untranslated.
  'home.whatItIs': 'Qué es esto',
  'nav.home-facet': 'Inicio',
  'nav.work-facet': 'Trabajar en un dominio',
  'nav.build-facet': 'Crear una empresa',
  'nav.platform-facet': 'La plataforma',
  'nav.gov-facet': 'Gobernanza y confianza',
  'nav.system-facet': 'Sistema',
  'nav.ai-tools': 'Herramientas de IA',
  'nav.qep': 'Plataforma del Corán',
  'nav.genesis': 'Recorrido Genesis',
  'nav.vsb': 'Estudio de creación VSB',
  'nav.vsb-cockpit': 'Cabina VSB',
  'nav.business-plan': 'Plan de negocio',
  'nav.management': 'Sistemas de gestión',
  'nav.economy': 'Economía',
  'nav.native-ai': 'IA interna',
  'nav.ceo': 'Organización viva',
  'nav.resource-fabric': 'Tejido de recursos',
  'nav.reactor-studio': 'Estudio de reactor',
  'nav.bto': 'Fabricación por pedido',
  'nav.digital-twins': 'Gemelos digitales',
  'nav.transformation': 'Transformación',
  'nav.sovereign-evolution': 'Evolución soberana',
  'nav.governance-hub': 'Centro de gobernanza',
  'nav.change-control': 'Control de cambios',
  'nav.operations': 'Excelencia operativa',
  'nav.coe': 'Centro de excelencia',
  'nav.creator': 'Estudio del creador',
  'nav.contribute': 'Contribuir',
  'nav.admin': 'Control de entidad',

  'home.eyebrow': 'Workstation IDBO · Centro de Mando',
  'settings.title': 'Ajustes del sistema',
  'tool.result': 'Resultado',
  'avatar.attachImage': 'Adjuntar una imagen',
  'dialog.close': 'Cerrar',
  'home.title.concept': 'Concepto',
  'home.title.commercialisation': 'Comercialización',
  'home.welcome': 'Bienvenido',
  'home.intro': 'Mediado por IA, sobre la IA nativa de Workstation.',
  'home.intro.work': 'Trabaja en tu dominio ahora',
  'home.intro.or': 'o',
  'home.intro.build': 'crea una empresa viva',
  'home.intro.tail': 'que se gestiona sola.',
  'home.searchMesh': 'Buscar',
  'home.consultCEO': 'Consultar al CEO',
  'home.journey1.eyebrow': 'Oferta 1 · Trabaja ahora',
  'home.journey1.title': 'Trabajar en un Dominio',
  'home.journey1.cta': 'Abrir Dominios',
  'home.journey2.eyebrow': 'Oferta 2 · Crea una empresa',
  'home.journey2.title': 'Concepto → Comercialización',
  'home.journey2.cta': 'Iniciar un Genesis',
  'home.platform': 'La Plataforma',
  'home.recent': 'Continuar · Trabajo reciente',
  'home.myWork': 'Mi Trabajo',
  'home.organism': 'Organismo Vivo',
  'home.openOrganism': 'Abrir Organismo',
  'navsec.home-facet': 'Inicio', 'navsec.domains-facet': 'Dominios', 'navsec.vsb-facet': 'Empresas VSB',
  'navsec.econ-facet': 'Transformación y Economía', 'navsec.gov-facet': 'Gobernanza y Confianza', 'navsec.dev-facet': 'Desarrollador y Sistema',
  'navsec.work-facet': 'Trabajar en un dominio', 'navsec.build-facet': 'Crear una empresa', 'navsec.platform-facet': 'Plataforma', 'navsec.system-facet': 'Sistema',
  'nav.dashboard': 'Panel', 'nav.my-work': 'Mi Trabajo', 'nav.organism': 'Organismo', 'nav.projects': 'Proyectos',
  'nav.marketplace': 'Mercado', 'nav.wallet': 'Cartera', 'nav.deliverables': 'Entregables', 'nav.compliance': 'Cumplimiento',
  'nav.constitution': 'Constitución', 'nav.settings': 'Ajustes', 'nav.domains': 'Resumen',
  'nav.religion': 'Religión', 'nav.science': 'Ciencia', 'nav.education': 'Educación', 'nav.law': 'Derecho', 'nav.care': 'Cuidado', 'nav.employment': 'Empleo',
  'domains.eyebrow': 'Workstation IDBO · Oferta 1', 'domains.title': 'Dominios',
  'domains.intro.lead': 'Herramientas y recursos específicos del dominio, mediados por IA',
  'domains.off1.tag': 'Oferta 1 · Estás aquí', 'domains.off1.title': 'Trabaja ahora con herramientas de dominio',
  'domains.off2.tag': 'Oferta 2', 'domains.off2.title': 'Establece una empresa viva',
  'domains.six': 'Los seis dominios', 'domains.browseAll': 'Ver las', 'domains.tools': 'herramientas', 'domains.open': 'Abrir',
};

const ur: Dict = {
  // W373 — the 30 keys that were still falling back to English (mostly navigation,
  // shown on every screen). Product nouns (VSB, Genesis, CoE) stay untranslated.
  'home.whatItIs': 'یہ کیا ہے',
  'nav.home-facet': 'ہوم',
  'nav.work-facet': 'شعبے میں کام',
  'nav.build-facet': 'ادارہ بنائیں',
  'nav.platform-facet': 'پلیٹ فارم',
  'nav.gov-facet': 'گورننس اور اعتماد',
  'nav.system-facet': 'نظام',
  'nav.ai-tools': 'اے آئی ٹولز',
  'nav.qep': 'قرآن پلیٹ فارم',
  'nav.genesis': 'جینیسس سفر',
  'nav.vsb': 'VSB اسپان اسٹوڈیو',
  'nav.vsb-cockpit': 'VSB کاک پٹ',
  'nav.business-plan': 'کاروباری منصوبہ',
  'nav.management': 'انتظامی نظام',
  'nav.economy': 'معیشت',
  'nav.native-ai': 'اِن ہاؤس اے آئی',
  'nav.ceo': 'زندہ تنظیم',
  'nav.resource-fabric': 'ریسورس فیبرک',
  'nav.reactor-studio': 'ری ایکٹر اسٹوڈیو',
  'nav.bto': 'بلڈ ٹو آرڈر',
  'nav.digital-twins': 'ڈیجیٹل ٹوئنز',
  'nav.transformation': 'تبدیلی',
  'nav.sovereign-evolution': 'خودمختار ارتقا',
  'nav.governance-hub': 'گورننس مرکز',
  'nav.change-control': 'تبدیلی کنٹرول',
  'nav.operations': 'آپریشنل ایکسیلنس',
  'nav.coe': 'مرکزِ اعلیٰ',
  'nav.creator': 'کری ایٹر اسٹوڈیو',
  'nav.contribute': 'شراکت',
  'nav.admin': 'اینٹیٹی کنٹرول',

  'home.eyebrow': 'ورک سٹیشن IDBO · کمانڈ سینٹر',
  'settings.title': 'سسٹم کی ترتیبات',
  'tool.result': 'نتیجہ',
  'avatar.attachImage': 'تصویر منسلک کریں',
  'dialog.close': 'بند کریں',
  'home.title.concept': 'تصور',
  'home.title.commercialisation': 'تجارتی کاری',
  'home.welcome': 'خوش آمدید',
  'home.intro': 'اے آئی کی وساطت سے، ورک سٹیشن کے اپنے مقامی اے آئی پر۔',
  'home.intro.work': 'ابھی اپنے شعبے میں کام کریں',
  'home.intro.or': 'یا',
  'home.intro.build': 'ایک زندہ ادارہ بنائیں',
  'home.intro.tail': 'جو خود کو چلاتا ہے۔',
  'home.searchMesh': 'تلاش کریں',
  'home.consultCEO': 'سی ای او سے مشورہ',
  'home.journey1.eyebrow': 'پیشکش 1 · ابھی کام کریں',
  'home.journey1.title': 'کسی شعبے میں کام کریں',
  'home.journey1.cta': 'شعبے کھولیں',
  'home.journey2.eyebrow': 'پیشکش 2 · ادارہ بنائیں',
  'home.journey2.title': 'تصور ← تجارتی کاری',
  'home.journey2.cta': 'جینیسس شروع کریں',
  'home.platform': 'پلیٹ فارم',
  'home.recent': 'جاری رکھیں · حالیہ کام',
  'home.myWork': 'میرا کام',
  'home.organism': 'زندہ نظام',
  'home.openOrganism': 'نظام کھولیں',
  'navsec.home-facet': 'ہوم', 'navsec.domains-facet': 'شعبے', 'navsec.vsb-facet': 'VSB ادارے',
  'navsec.econ-facet': 'تبدیلی و معیشت', 'navsec.gov-facet': 'گورننس و اعتماد', 'navsec.dev-facet': 'ڈویلپر و سسٹم',
  'navsec.work-facet': 'کسی شعبے میں کام', 'navsec.build-facet': 'ادارہ بنائیں', 'navsec.platform-facet': 'پلیٹ فارم', 'navsec.system-facet': 'سسٹم',
  'nav.dashboard': 'ڈیش بورڈ', 'nav.my-work': 'میرا کام', 'nav.organism': 'زندہ نظام', 'nav.projects': 'منصوبے',
  'nav.marketplace': 'مارکیٹ', 'nav.wallet': 'والٹ', 'nav.deliverables': 'تیار نتائج', 'nav.compliance': 'تعمیل',
  'nav.constitution': 'آئین', 'nav.settings': 'ترتیبات', 'nav.domains': 'جائزہ',
  'nav.religion': 'مذہب', 'nav.science': 'سائنس', 'nav.education': 'تعلیم', 'nav.law': 'قانون', 'nav.care': 'نگہداشت', 'nav.employment': 'روزگار',
  'domains.eyebrow': 'ورک سٹیشن IDBO · پیشکش 1', 'domains.title': 'شعبے',
  'domains.intro.lead': 'شعبہ جاتی، اے آئی کی وساطت سے اوزار و وسائل',
  'domains.off1.tag': 'پیشکش 1 · آپ یہاں ہیں', 'domains.off1.title': 'ابھی شعبہ جاتی اوزار سے کام کریں',
  'domains.off2.tag': 'پیشکش 2', 'domains.off2.title': 'ایک زندہ ادارہ قائم کریں',
  'domains.six': 'چھ شعبے', 'domains.browseAll': 'سب دیکھیں', 'domains.tools': 'اوزار', 'domains.open': 'کھولیں',
};

//  G48 (W1904) - a locale kept as a file is offered only once its file holds a string (P3.6 clause 3: a language that
//  changes nothing is not offered); every string it does not hold is shown in English.
const ms: Dict = msStrings as Dict;
const DICTS: Record<string, Dict> = { en, ar, fr, es, ur, ...(Object.keys(ms).length ? { ms } : {}) };

/**
 * W370 — apply the user's language + text direction to the DOCUMENT.
 *
 * `isRTL` and the per-component `rtl` flag already existed, so individual components could flip,
 * but nothing ever set `dir` on <html>. Without it the browser's own direction handling never
 * engages: default text alignment, scrollbar side, logical CSS properties and caret behaviour all
 * stayed left-to-right, so Arabic and Urdu read as LTR pages with Arabic glyphs. Setting it here
 * makes the whole interface genuinely right-to-left.
 */
export function applyDocumentDirection(lang?: string): void {
  try {
    const code = lang ?? getPrefs().language ?? 'en';
    const root = document.documentElement;
    root.setAttribute('lang', code);
    root.setAttribute('dir', isRTL(code) ? 'rtl' : 'ltr');
  } catch { silenceIsRight('with no document, as in tests, there is no page direction to apply')(); }
}

/** What is ACTUALLY translated for a language, so the UI can state coverage without overclaiming. */
/** P3.6 clause (3) — the codes this interface ACTUALLY has a dictionary for, derived from `DICTS`.
 *
 * The language picker offered twelve languages and five dictionaries exist, so seven of them silently
 * changed nothing but the stored preference. A hard-coded list "fails this whatever it contains", so the
 * list is computed: add a dictionary and the option appears, with nothing else to remember.
 *
 * `en` is included because it is the source language — `coverageFor` reports `hasDict: false` for it
 * deliberately (there is no en dictionary to look a key up in; the key IS the English), and an interface
 * picker that omitted English would be absurd.
 */
export function interfaceLanguageCodes(): string[] {
  return Object.keys(DICTS);
}

/** Those of `list` the interface can actually render, matched on the BASE code so a BCP-47 tag
 *  (`ar-SA`) resolves against a dictionary keyed `ar`. Returns the same objects, never copies with
 *  rewritten labels. */
export function interfaceLanguages<T extends { code: string }>(list: T[]): T[] {
  const have = new Set(interfaceLanguageCodes());
  return list.filter((l) => have.has(baseLang(l.code)));
}

export function coverageFor(lang?: string): { hasDict: boolean; keys: number; rtl: boolean } {
  const base = baseLang(lang ?? getPrefs().language);
  const dict = DICTS[base];
  return { hasDict: !!dict && base !== 'en', keys: dict ? Object.keys(dict).length : 0, rtl: isRTL(base) };
}

export function translate(key: string, lang?: string, fallback?: string): string {
  const base = baseLang(lang ?? getPrefs().language);
  return DICTS[base]?.[key] ?? en[key] ?? fallback ?? key;
}

// Hook: returns t(key, fallback) bound to the current language, and re-renders when the user changes it.
export function useT() {
  const [lang, setLang] = useState<string>(() => getPrefs().language || 'en');
  useEffect(() => {
    const onPrefs = () => setLang(getPrefs().language || 'en');
    window.addEventListener('ws:user-prefs', onPrefs);
    return () => window.removeEventListener('ws:user-prefs', onPrefs);
  }, []);
  const t = useCallback((key: string, fallback?: string) => translate(key, lang, fallback), [lang]);
  return { t, lang, rtl: isRTL(lang) };
}
