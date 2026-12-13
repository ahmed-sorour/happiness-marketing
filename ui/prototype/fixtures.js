/* SYNTHETIC FIXTURES — invented for design review. Not brand-approved, not live data.
   Shapes follow docs/contract.ar.md (Brand, Proposal, Revision, Approval, ProductionTask).
   Fields marked "proposed" are UI needs not yet in the contract. */
window.HM_FIXTURES = {
  orgName: { ar: "هابينس لاب", en: "happiness lab" },
  users: {
    approver: { id: "u-lead", name: { ar: "مسؤول التسويق", en: "Marketing lead" }, canApprove: true },
    viewer: { id: "u-view", name: { ar: "عضو فريق (عرض فقط)", en: "Team member (view only)" }, canApprove: false }
  },
  brands: [
    {
      id: "royal-fit-hub",
      name: "Royal Fit Hub",
      model: "ecommerce", // proposed field
      intel: {
        completeness: 72,
        sections: [
          { key: "offer", conf: "medium", source: { ar: "مدخل يدوي من المالك (تجريبي)", en: "Owner input (synthetic)" },
            text: { ar: "متجر إلكتروني لمكملات التغذية الرياضية والملابس الرياضية. متوسط السلة تقديري.", en: "Online store for sports nutrition and activewear. Basket size is an estimate." } },
          { key: "audience", conf: "medium", source: { ar: "افتراض تصميمي", en: "Design assumption" },
            text: { ar: "رواد الصالات الرياضية 20–35 سنة، والمبتدئون الباحثون عن نتائج سريعة.", en: "Gym-goers aged 20–35 and beginners looking for quick results." } },
          { key: "voice", conf: "low", source: { ar: "غير متوفر — مطلوب دليل البراند", en: "Missing — brand guide needed" },
            text: { ar: "حماسي ومباشر. لم يُعتمد دليل نبرة رسمي بعد.", en: "Energetic and direct. No approved voice guide yet." }, gap: true },
          { key: "competitors", conf: "low", source: { ar: "غير متوفر", en: "Not provided" },
            text: { ar: "لم تُحدَّد قائمة المنافسين.", en: "No competitor list provided." }, gap: true }
        ]
      }
    },
    {
      id: "maktab-almotakhasis",
      name: { ar: "مكتب المتخصص للضرائب والمحاسبة", en: "Al-Mutakhasis Tax & Accounting" },
      model: "services",
      intel: {
        completeness: 58,
        sections: [
          { key: "offer", conf: "medium", source: { ar: "مدخل يدوي (تجريبي)", en: "Manual input (synthetic)" },
            text: { ar: "استشارات ضريبية ومحاسبية للشركات الصغيرة والمتوسطة، وإعداد الإقرارات.", en: "Tax and accounting advisory for SMEs, including return preparation." } },
          { key: "audience", conf: "medium", source: { ar: "افتراض تصميمي", en: "Design assumption" },
            text: { ar: "أصحاب المنشآت الصغيرة والمديرون الماليون قبل مواعيد الإقرارات.", en: "Small-business owners and finance managers ahead of filing deadlines." } },
          { key: "voice", conf: "medium", source: { ar: "افتراض تصميمي", en: "Design assumption" },
            text: { ar: "رصين وموثوق وواضح، بلا وعود مبالغ فيها.", en: "Measured, trustworthy and clear; no overpromising." } },
          { key: "competitors", conf: "low", source: { ar: "غير متوفر", en: "Not provided" },
            text: { ar: "لم تُحدَّد قائمة المنافسين.", en: "No competitor list provided." }, gap: true }
        ]
      }
    }
  ],
  proposals: [
    {
      id: 101, brand_id: "royal-fit-hub", status: "in_review",
      title: { ar: "حملة العودة للتمرين — يناير", en: "Back-to-training — January" },
      versions: [{
        version: 1, created: "2026-12-08",
        brief: {
          ar: "الهدف: رفع مبيعات حزم المكملات للمشتركين الجدد في الصالات خلال يناير.\nالجمهور: رواد الصالات الجدد 20–35.\nالرسالة: «ابدأ صح من أول أسبوع».\nالقنوات: إنستغرام، تيك توك، رسائل للعملاء الحاليين.",
          en: "Goal: grow supplement bundle sales to new gym members in January.\nAudience: new gym-goers 20–35.\nMessage: “Start right from week one.”\nChannels: Instagram, TikTok, existing-customer messages."
        },
        budget: { value: 45000, currency: "EGP", prov: "estimate", basis: { ar: "افتراض تصميمي — لا توجد بيانات إنفاق سابقة", en: "Design assumption — no past spend data" } },
        kpis: [
          { key: "orders", value: "320–410", prov: "estimate", basis: { ar: "نطاق تقديري", en: "Estimated range" } },
          { key: "roas", value: "2.1–2.8×", prov: "estimate", basis: { ar: "يتطلب ربط بيانات التكلفة", en: "Needs cost data connected" } }
        ],
        reco: { ar: "اختبار عرض الحزمة مقابل خصم النسبة على 20٪ من الميزانية قبل التوسع.", en: "Test bundle offer vs. percentage discount on 20% of budget before scaling." }
      }],
      revisions: [], approval: null
    },
    {
      id: 102, brand_id: "royal-fit-hub", status: "draft",
      title: { ar: "إطلاق خط الملابس الرياضية", en: "Activewear line launch" },
      versions: [{ version: 1, created: "2026-12-10",
        brief: { ar: "مسودة أولية: تعريف الجمهور بالخط الجديد عبر محتوى مع مدربين.", en: "Early draft: introduce the new line through trainer-led content." },
        budget: null, kpis: [], reco: null }],
      revisions: [], approval: null
    },
    {
      id: 201, brand_id: "maktab-almotakhasis", status: "changes_requested",
      title: { ar: "موسم الإقرارات — جذب عملاء محتملين", en: "Filing season — lead generation" },
      versions: [{ version: 1, created: "2026-12-05",
        brief: { ar: "الهدف: طلبات استشارة من الشركات الصغيرة قبل موعد الإقرار.\nالقنوات: لينكدإن، بحث جوجل، صفحة هبوط.\nالعرض: جلسة مراجعة أولية مجانية.", en: "Goal: consultation requests from SMEs before the filing deadline.\nChannels: LinkedIn, Google Search, landing page.\nOffer: free initial review session." },
        budget: { value: 30000, currency: "EGP", prov: "estimate", basis: { ar: "افتراض تصميمي", en: "Design assumption" } },
        kpis: [{ key: "leads", value: "60–90", prov: "estimate", basis: { ar: "نطاق تقديري", en: "Estimated range" } }],
        reco: { ar: "إضافة نموذج تأهيل قصير لتقليل الطلبات غير المناسبة.", en: "Add a short qualification form to reduce unqualified requests." } }],
      revisions: [{ id: 9001, version: 1, status: "open", author: "u-lead", created: "2026-12-06",
        comment: "العرض «مجاني» يحتاج مراجعة قانونية وتوضيح حدوده قبل الاعتماد." }],
      approval: null
    },
    {
      id: 202, brand_id: "maktab-almotakhasis", status: "approved",
      title: { ar: "سلسلة محتوى: أخطاء ضريبية شائعة", en: "Content series: common tax mistakes" },
      versions: [
        { version: 1, created: "2026-11-20", brief: { ar: "خمس منشورات تعليمية.", en: "Five educational posts." }, budget: null, kpis: [], reco: null },
        { version: 2, created: "2026-11-24",
          brief: { ar: "خمس منشورات تعليمية وفيديو قصير، مع مراجعة فنية من مستشار قبل النشر.", en: "Five educational posts and one short video, each technically reviewed by an advisor before publishing." },
          budget: null, kpis: [], reco: null }
      ],
      revisions: [{ id: 9000, version: 1, status: "resolved", author: "u-lead", created: "2026-11-21", comment: "أضيفوا فيديو قصيرًا ومراجعة فنية." }],
      approval: { id: 7000, version: 2, approver: "u-lead", approved_at: "2026-11-25T10:12:00" }
    }
  ],
  tasks: [
    { id: 5001, approval_id: 7000, proposal_id: 202, kind: "copy", owner: { ar: "كاتب المحتوى", en: "Copywriter" }, status: "done" },
    { id: 5002, approval_id: 7000, proposal_id: 202, kind: "design", owner: { ar: "المصمم", en: "Designer" }, status: "in_progress" },
    { id: 5003, approval_id: 7000, proposal_id: 202, kind: "video", owner: { ar: "منتج الفيديو", en: "Video producer" }, status: "todo" }
  ],
  // proposed: creative assets are not in the contract yet.
  assets: [
    { id: 8001, task_id: 5002, format: "square", state: "ready", headline: { ar: "3 أخطاء تكلّفك غرامة", en: "3 mistakes that cost you a penalty" } },
    { id: 8002, task_id: 5002, format: "feed", state: "ready", headline: { ar: "موعد الإقرار يقترب — راجِع قبل أن تُقدِّم", en: "Deadline is close — review before you file" } },
    { id: 8003, task_id: 5003, format: "story", state: "pending", headline: { ar: "", en: "" } }
  ],
  taskKinds: ["copy", "design", "video", "voice"], // canonical contract (PR #1 @ b839f47)
  taskOwners: {
    copy: { ar: "كاتب المحتوى", en: "Copywriter" },
    design: { ar: "المصمم", en: "Designer" },
    video: { ar: "منتج الفيديو", en: "Video producer" },
    voice: { ar: "معلّق الصوت", en: "Voice-over artist" }
  }
};
