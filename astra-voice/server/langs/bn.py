"""Bengali / Bangla (বাংলা)."""

from ._table import number_table

CODE, NAME, NATIVE_NAME, SCRIPT = "bn", "Bengali", "বাংলা", "Bengali"
LOCALE = SARVAM_CODE = "bn-IN"
REVIEW = "draft, pending native-speaker review (new)"

MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই",
          "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]

LINES = {
    "greeting": ("নমস্কার {name}, আমি {business} থেকে Astra বলছি।", "Nomoshkar {name}, ami {business} theke Astra bolchhi."),
    "safety_notice": ("আপনার নিরাপত্তার জন্য: আমরা কখনও ব্যাঙ্কের OTP, PIN, পাসওয়ার্ড বা পুরো কার্ড নম্বর চাইব না। "
                      "আমরা শুধু এই কলের সময় পাঠানো {business} কল কোডটি জিজ্ঞাসা করব। "
                      "আপনি যেকোনো সময় কল কেটে আমাদের SMS-এর নম্বরে আবার ফোন করতে পারেন, অথবা কোনো মানুষের সঙ্গে কথা বলতে চাইতে পারেন।",
                      "Apnar nirapottar jonno: amra kokhono bank-er OTP, PIN, password ba puro card number chaibo na. "
                      "Amra shudhu ei call-er somoy pathano {business} call code-ti jiggasha korbo. "
                      "Apni jekono somoy call kete amader SMS-er number-e abar phone korte paren, othoba kono manusher shonge kotha bolte chaite paren."),
    "privacy_notice": ("এই কলটি রেকর্ড করা হচ্ছে। উদ্দেশ্য: {business}-এর জন্য আপনার KYC তথ্য নিশ্চিত করা। "
                       "আমরা রেকর্ডিং {retention} দিন রাখি, তারপর মুছে ফেলি। "
                       "অভিযোগের জন্য আমাদের অভিযোগ আধিকারিকের সঙ্গে {grievance}-এ যোগাযোগ করুন। "
                       "আপনি যেকোনো সময় 'বন্ধ করুন' বলে থামাতে পারেন। আপনি 'আস্তে বলুন' বা 'পরে ফোন করুন' ও বলতে পারেন।",
                       "Ei call-ti record kora hochchhe. Uddeshyo: {business}-er jonno apnar KYC tothyo nishchit kora. "
                       "Amra recording {retention} din rakhi, tarpor muchhe feli. "
                       "Obhijoger jonno amader obhijog adhikariker shonge {grievance}-e jogajog korun. "
                       "Apni jekono somoy 'bondho korun' bole thamate paren. Apni 'aaste bolun' ba 'pore phone korun' o bolte paren."),
    "consent_ask": ("আপনি কি এই রেকর্ড হওয়া কলটি চালিয়ে যেতে সম্মত? দয়া করে হ্যাঁ বা না বলুন।",
                    "Apni ki ei record howa call-ti chaliye jete shommoto? Doya kore hyan ba na bolun."),
    "helper_ask": ("কেউ আপনাকে সাহায্য করলে, আমরা তা আপনার রেকর্ডে লিখে রাখি। এই কলে পরিবারের কেউ কি আপনাকে সাহায্য করছেন?",
                   "Keu apnake shahajjo korle, amra ta apnar record-e likhe rakhi. Ei call-e poribarer keu ki apnake shahajyo korchhen?"),
    "helper_noted": ("ধন্যবাদ। যিনি সাহায্য করছেন তিনি কলে থাকতে পারেন, কিন্তু উত্তর {name}-কেই দিতে হবে। "
                     "আমরা {name}-এর রেজিস্টার্ড ফোনে একটি কোডও পাঠাব।",
                     "Dhonnobad. Jini shahajyo korchhen tini call-e thakte paren, kintu uttor {name}-kei dite hobe. "
                     "Amra {name}-er registered phone-e ekti code-o pathabo."),
    "progress_start": ("এখন কয়েকটি ছোট যাচাই, প্রায় দুই মিনিট লাগবে।", "Ekhon koyekti chhoto jachai, prai dui minit lagbe."),
    "last_one": ("শেষ প্রশ্ন।", "Shesh proshno."),
    "yesno_only": ("দয়া করে শুধু হ্যাঁ বা না বলুন।", "Doya kore shudhu hyan ba na bolun."),
    "refused": ("কোনো সমস্যা নেই, আমরা আর এগোব না। আপনার সময়ের জন্য ধন্যবাদ। নমস্কার।",
                "Kono shomossha nei, amra ar egobo na. Apnar shomoyer jonno dhonnobad. Nomoshkar."),
    "stopped": ("ঠিক আছে, আমি কলটি বন্ধ করেছি। আর কিছু জিজ্ঞাসা করা হবে না। ধন্যবাদ। নমস্কার।",
                "Thik achhe, ami call-ti bondho korechhi. Ar kichhu jiggasha kora hobe na. Dhonnobad. Nomoshkar."),
    "callback_ok": ("কোনো সমস্যা নেই। আমরা আপনাকে পরে আবার ফোন করব। ধন্যবাদ। নমস্কার।",
                    "Kono shomossha nei. Amra apnake pore abar phone korbo. Dhonnobad. Nomoshkar."),
    "slower_ok": ("নিশ্চয়ই, আমি আস্তে বলব।", "Nishchoyi, ami aaste bolbo."),
    "thanks": ("ধন্যবাদ।", "Dhonnobad."),
    "astra_id_notice": ("প্রয়োজনে আমরা আপনার 4 অঙ্কের Astra ID-ও জিজ্ঞেস করতে পারি। এটি আপনার শাখা আপনাকে সরাসরি, স্লিপে বা পাসবুকের স্ট্যাম্পে দিয়েছে। আমরা এটি কখনও SMS-এ পাঠাই না, এবং এটি ব্যাংক OTP নয়।", "Proyojone amra apnar 4 onker Astra ID-o jiggesh korte pari. Eti apnar shakha apnake shorashori, slipe ba passbooker stampe diyechhe. Amra eti kokhono SMS-e pathai na, ebong eti bank OTP noy."),
    "astra_id_ask": ("অনুগ্রহ করে আপনার 4 অঙ্কের Astra ID বলুন। এটি আপনার শাখার স্লিপে বা পাসবুকের স্ট্যাম্পে আছে।", "Onugroho kore apnar 4 onker Astra ID bolun. Eti apnar shakhar slipe ba passbooker stampe achhe."),
    "astra_id_ask_extra": ("বাড়তি নিরাপত্তার জন্য, অনুগ্রহ করে আপনার শাখার স্লিপের 4 অঙ্কের Astra ID-ও বলুন।", "Barti niraptar jonno, onugroho kore apnar shakhar sliper 4 onker Astra ID-o bolun."),
    "astra_id_rephrase": ("অনুগ্রহ করে আপনার Astra ID-এর 4টি অঙ্ক একটি একটি করে বলুন।", "Onugroho kore apnar Astra ID-er 4ti onko ekti ekti kore bolun."),
    "astra_id_wrong": ("এই Astra ID আমাদের রেকর্ডের সাথে মিলছে না। অনুগ্রহ করে স্লিপ দেখে আরেকবার বলুন।", "Ei Astra ID amader recorder sathe milchhe na. Onugroho kore slip dekhe arekbar bolun."),
    "astra_id_ok": ("ধন্যবাদ, আপনার Astra ID মিলেছে।", "Dhonnobad, apnar Astra ID milechhe."),
    "astra_id_none": ("কোনো সমস্যা নেই।", "Kono shomossha nei."),
    "dob_ask": ("আপনার পরিচয় নিশ্চিত করতে, দয়া করে আপনার জন্মতারিখ বলুন। যেমন: 03 জুন 2000।",
                "Apnar porichoy nishchit korte, doya kore apnar jonmotarikh bolun. Jemon: 03 June 2000."),
    "dob_rephrase": ("আপনার জন্মতারিখ এভাবে বলুন: 03 জুন 2000।", "Apnar jonmotarikh evabe bolun: 03 June 2000."),
    "dob_options": ("শুধু সংখ্যাগুলো বলুন: আগে দিন, তারপর মাস, তারপর বছর।",
                    "Shudhu shongkhyagulo bolun: age din, tarpor mash, tarpor bochhor."),
    "heard": ("আমি শুনলাম: {value}।", "Ami shunlam: {value}."),
    "match": ("এটি আমাদের রেকর্ডের সঙ্গে মিলেছে।", "Eti amader record-er shonge milechhe."),
    "no_match": ("এটি আমাদের রেকর্ডের সঙ্গে মিলছে না।", "Eti amader record-er shonge milchhe na."),
    "pan_ask": ("দয়া করে আপনার PAN কার্ডের শেষ চারটি সংখ্যা বলুন।", "Doya kore apnar PAN card-er shesh charti shongkhya bolun."),
    "pan_rephrase": ("দয়া করে PAN কার্ডের চারটি সংখ্যা একটি একটি করে বলুন।",
                     "Doya kore PAN card-er charti shongkhya ekti ekti kore bolun."),
    "pan_options": ("শুধু চারটি সংখ্যা বলুন, যেমন: 1, 2, 3, 4।", "Shudhu charti shongkhya bolun, jemon: 1, 2, 3, 4."),
    "otp_ask": ("আমি এইমাত্র আপনার রেজিস্টার্ড মোবাইল নম্বরে {business} থেকে একটি 4 সংখ্যার কল কোড SMS করে পাঠিয়েছি। "
                "দয়া করে 4টি সংখ্যা আমাকে পড়ে শোনান।",
                "Ami eimatro apnar registered mobile number-e {business} theke ekti 4 shongkhyar call code SMS kore pathiyechhi. "
                "Doya kore 4-ti shongkhya amake pore shonan."),
    "otp_rephrase": ("দয়া করে {business}-এর SMS খুলে 4টি সংখ্যা একটি একটি করে পড়ুন।",
                     "Doya kore {business}-er SMS khule 4-ti shongkhya ekti ekti kore porun."),
    "otp_ok": ("ধন্যবাদ, কোড মিলেছে।", "Dhonnobad, code milechhe."),
    "otp_wrong": ("কোডটি মিলছে না।", "Code-ti milchhe na."),
    "otp_unavailable": ("এখন SMS কোড পাঠানো যায়নি, তাই একজন কর্মী এই কলটি আবার যাচাই করবেন।",
                        "Ekhon SMS code pathano jayni, tai ekjon kormi ei call-ti abar jachai korben."),
    "verify_failed": ("দুঃখিত, আমি আপনার পরিচয় নিশ্চিত করতে পারিনি। {business}-এর একজন কর্মী আপনাকে ফোন করবেন। নমস্কার।",
                      "Dukkhito, ami apnar porichoy nishchit korte parini. {business}-er ekjon kormi apnake phone korben. Nomoshkar."),
    "confirm_name": ("আমাদের রেকর্ডে আপনার নাম {value}। এটা কি ঠিক?", "Amader record-e apnar naam {value}. Eta ki thik?"),
    "confirm_address": ("আমাদের রেকর্ডে আপনার ঠিকানা {value}। এটা কি ঠিক?", "Amader record-e apnar thikana {value}. Eta ki thik?"),
    "ask_correct_name": ("ঠিক আছে। দয়া করে আপনার সঠিক নাম বলুন।", "Thik achhe. Doya kore apnar shothik naam bolun."),
    "ask_correct_address": ("ঠিক আছে। দয়া করে আপনার সঠিক ঠিকানা বলুন।", "Thik achhe. Doya kore apnar shothik thikana bolun."),
    "correction_repeat": ("আমি শুনলাম: {value}। এটা কি ঠিক?", "Ami shunlam: {value}. Eta ki thik?"),
    "correction_saved": ("ধন্যবাদ, আমাদের কর্মীরা আপডেট করার জন্য আমি এটি লিখে রেখেছি।",
                         "Dhonnobad, amader kormira update korar jonno ami eti likhe rekhechhi."),
    "closing_ok": ("আপনার সব তথ্য নিশ্চিত হয়েছে। ধন্যবাদ, {name}। আপনার দিন ভালো কাটুক। নমস্কার।",
                   "Apnar shob tothyo nishchit hoyechhe. Dhonnobad, {name}. Apnar din bhalo katuk. Nomoshkar."),
    "closing_corrections": ("ধন্যবাদ, {name}। আপনার তথ্য নিশ্চিত হয়েছে, এবং আমাদের কর্মীরা আপনার সংশোধনটি দেখবেন। নমস্কার।",
                            "Dhonnobad, {name}. Apnar tothyo nishchit hoyechhe, ebong amader kormira apnar shongshodhonti dekhben. Nomoshkar."),
    "handoff": ("নিশ্চয়ই। আমি {business}-এর একজন কর্মীকে আপনাকে ফোন করতে বলব। ধন্যবাদ। নমস্কার।",
                "Nishchoyi. Ami {business}-er ekjon kormike apnake phone korte bolbo. Dhonnobad. Nomoshkar."),
    "too_many": ("দুঃখিত, আমার বুঝতে অসুবিধা হচ্ছে। একজন কর্মী আপনাকে ফোন করবেন। নমস্কার।",
                 "Dukkhito, amar bujhte oshubidha hochchhe. Ekjon kormi apnake phone korben. Nomoshkar."),
    "sorry_hear": ("দুঃখিত, আমি আপনার কথা শুনতে পাইনি। আবার বলবেন কি?", "Dukkhito, ami apnar kotha shunte paini. Abar bolben ki?"),
    "no_answer_end": ("এখনও আপনার কথা শুনতে পাচ্ছি না। আমরা পরে আবার ফোন করব। নমস্কার।",
                      "Ekhono apnar kotha shunte pachchhi na. Amra pore abar phone korbo. Nomoshkar."),
    "unclear": ("দুঃখিত, আমি বুঝতে পারিনি।", "Dukkhito, ami bujhte parini."),
    "lang_offer": ("অন্য ভাষায় কথা বলতে চাইলে, শুধু সেই ভাষার নাম বলুন।", "Onno bhashay kotha bolte chaile, shudhu sei bhashar naam bolun."),
    "lang_switched": ("নিশ্চয়ই, আমরা বাংলায় কথা বলি।", "Nishchoyi, amra Banglay kotha boli."),
    "resume_bridge": ("যেখানে থেমেছিলাম সেখান থেকে বলছি:", "Jekhane themechhilam shekhan theke bolchhi:"),
    "continue_check": ("আমরা কি এগোব?", "Amra ki egobo?"),
    "finish_notice_first": ("এক মুহূর্ত, আগে আমাকে বিজ্ঞপ্তিটি শেষ করতে দিন।", "Ek muhurto, age amake biggoptiti shesh korte din."),
    "side_future_call": ("হ্যাঁ, আপনি চাইলে আমরা আবার ফোন করতে পারি। আপনি যেকোনো সময় 'পরে ফোন করুন' বলতে পারেন।",
                         "Hyan, apni chaile amra abar phone korte pari. Apni jekono somoy 'pore phone korun' bolte paren."),
    "side_purpose": ("এই কলটি শুধু {business}-এর জন্য আপনার KYC তথ্য নিশ্চিত করতে। "
                     "আমরা কখনও আপনার ব্যাঙ্কের OTP, PIN বা পাসওয়ার্ড চাইব না।",
                     "Ei call-ti shudhu {business}-er jonno apnar KYC tothyo nishchit korte. "
                     "Amra kokhono apnar bank-er OTP, PIN ba password chaibo na."),
    "side_identity": ("আমি Astra, {business}-এর একটি স্বয়ংক্রিয় ভয়েস অ্যাসিস্ট্যান্ট। আপনি যেকোনো সময় কোনো মানুষের সঙ্গে কথা বলতে চাইতে পারেন।",
                      "Ami Astra, {business}-er ekti swayongkriyo voice assistant. Apni jekono somoy kono manusher shonge kotha bolte chaite paren."),
    "side_how_long": ("এতে প্রায় দুই মিনিট লাগে।", "Ete pray dui minute lage."),
    "side_wait": ("নিশ্চয়ই, ধীরে সুস্থে। তৈরি হলে 'চালিয়ে যান' বলুন।", "Nishchoyi, dhire sustthe. Toiri hole 'chaliye jan' bolun."),
    "side_other": ("এই কলে আমি শুধু আপনার KYC তথ্য নিশ্চিত করতে সাহায্য করতে পারি। "
                   "অন্য কিছুর জন্য আপনি কোনো মানুষের সঙ্গে কথা বলতে চাইতে পারেন।",
                   "Ei call-e ami shudhu apnar KYC tothyo nishchit korte shahajyo korte pari. "
                   "Onyo kichhur jonno apni kono manusher shonge kotha bolte chaite paren."),
    "resume_declined": ("কোনো সমস্যা নেই। তার বদলে আমরা কি পরে আপনাকে ফোন করব?",
                        "Kono shomossha nei. Tar bodole amra ki pore apnake phone korbo?"),
    "emp_angry": ("অসুবিধার জন্য সত্যিই দুঃখিত। আমি তাড়াতাড়ি শেষ করব।", "Oshubidhar jonno shottiyi dukkhito. Ami taratari shesh korbo."),
    "emp_worried": ("আমি পুরোপুরি বুঝতে পারছি। এমন কলে সাবধান থাকা ভালো।", "Ami puropuri bujhte parchhi. Emon call-e shabdhan thaka bhalo."),
    "emp_confused": ("কোনো সমস্যা নেই, আমি আরও সহজ করে বলছি।", "Kono shomossha nei, ami aro shohoj kore bolchhi."),
    "emp_busy": ("নিশ্চয়ই, আমি সংক্ষেপে বলব।", "Nishchoyi, ami shongkhepe bolbo."),
    "emp_sad": ("শুনে খুব খারাপ লাগল। আমরা এটা অন্য সময় করতে পারি। আমি কি পরে আপনাকে ফোন করব?",
                "Shune khub kharap laglo. Amra eta onyo shomoy korte pari. Ami ki pore apnake phone korbo?"),
    "still_there": ("আপনি কি লাইনে আছেন? ধীরে সুস্থে বলুন, আমি শুনছি।", "Apni ki line-e achhen? Dhire sustthe bolun, ami shunchhi."),
    "options_offer": ("আমি আপনাকে ঠিকভাবে সাহায্য করতে চাই। "
                      "আমরা KYC চালিয়ে যেতে পারি, আমি একজন কর্মীকে আপনাকে ফোন করতে বলতে পারি, অথবা পরে আবার ফোন করতে পারি। "
                      "আপনি কী চান?",
                      "Ami apnake thikbhabe shahajyo korte chai. "
                      "Amra KYC chaliye jete pari, ami ekjon kormike apnake phone korte bolte pari, othoba pore abar phone korte pari. "
                      "Apni ki chan?"),
    "continue_check_2": ("এখন কি আমরা আপনার KYC-তে ফিরে যাব?", "Ekhon ki amra apnar KYC-te phire jabo?"),
    "continue_check_3": ("যেখানে থেমেছিলাম সেখান থেকে কি আবার শুরু করব?", "Jekhane themechhilam shekhan theke ki abar shuru korbo?"),
    "take_your_time": ("কোনো সমস্যা নেই, ধীরে সুস্থে। তৈরি হলে শুধু 'চালিয়ে যান' বলুন।",
                       "Kono shomossha nei, dhire sustthe. Toiri hole shudhu 'chaliye jan' bolun."),
    "kb_which_details": ("শুধু কয়েকটা ছোট জিনিস: আপনার জন্মতারিখ, SMS-এ পাঠানো 4 সংখ্যার কোড, আর আপনার নাম ও ঠিকানা মিলিয়ে দেখা। "
                         "এর বেশি কিছু নয়, আর কখনও আপনার ব্যাঙ্কের তথ্য নয়।",
                         "Shudhu koyekta chhoto jinish: apnar jonmotarikh, SMS-e pathano 4 shongkhyar code, ar apnar naam o thikana miliye dekha. "
                         "Er beshi kichhu noy, ar kokhono apnar bank-er tothyo noy."),
    "kb_why_kyc": ("KYC নিয়ম অনুযায়ী আর্থিক সংস্থাগুলিকে গ্রাহকের তথ্য হালনাগাদ রাখতে হয়। "
                   "এতে আপনার অ্যাকাউন্ট সচল থাকে এবং অপব্যবহার থেকে সুরক্ষিত থাকে।",
                   "KYC niyom onujayi arthik shongsthagulike grahoker tothyo halnagad rakhte hoy. "
                   "Ete apnar account shochol thake ebong opobyabohar theke shurokkhito thake."),
    "kb_if_not_done": ("তথ্য নিশ্চিত না হলে, আপডেট না হওয়া পর্যন্ত আপনার অ্যাকাউন্ট স্থগিত হতে পারে। এখন এতে মাত্র দুই মিনিট লাগে।",
                       "Tothyo nishchit na hole, update na howa porjonto apnar account sthogito hote pare. Ekhon ete matro dui minute lage."),
    "kb_cost": ("এর জন্য কোনো খরচ নেই। এই কলে আমরা কখনও আপনাকে টাকা দিতে বলব না।",
                "Er jonno kono khoroch nei. Ei call-e amra kokhono apnake taka dite bolbo na."),
    "kb_number_source": ("এটি আপনার {business} অ্যাকাউন্টে রেজিস্টার্ড মোবাইল নম্বর।",
                         "Eti apnar {business} account-e registered mobile number."),
    "kb_branch": ("হ্যাঁ, আপনি পরিচয়পত্র নিয়ে শাখাতেও যেতে পারেন। এই কল শুধু আপনার যাতায়াত বাঁচায়।",
                  "Hyan, apni porichoypotro niye shakhateo jete paren. Ei call shudhu apnar jatayat bachay."),
    "kb_data_safety": ("আপনার তথ্য শুধু {business}-এর কাছেই থাকে, এনক্রিপ্ট করে রাখা হয়, আর নির্দিষ্ট সময় পরে রেকর্ডিং মুছে ফেলা হয়।",
                       "Apnar tothyo shudhu {business}-er kachhei thake, encrypt kore rakha hoy, ar nirdishto shomoy pore recording muchhe phela hoy."),
    "kb_sms_code": ("কোডটি হল এই কলের সময় {business} থেকে আসা SMS-এর 4 সংখ্যার নম্বর। "
                    "এটা শুধু প্রমাণ করে যে এই ফোনটি আপনার। যদি এখনও না এসে থাকে, দয়া করে কয়েক সেকেন্ড অপেক্ষা করুন।",
                    "Code-ti holo ei call-er somoy {business} theke asha SMS-er 4 shongkhyar number. "
                    "Eta shudhu proman kore je ei phone-ti apnar. Jodi ekhono na eshe thake, doya kore koyek second opekkha korun."),
    "kb_how_are_you": ("আমি ভালো আছি, জিজ্ঞাসা করার জন্য ধন্যবাদ!", "Ami bhalo achhi, jiggasha korar jonno dhonnobad!"),
    "kb_thanks": ("আপনাকেও ধন্যবাদ, খুব ভালো লাগল!", "Apnakeo dhonnobad, khub bhalo laglo!"),
    "kb_time": ("এখন সময় {value}।", "Ekhon shomoy {value}."),
    "kb_unknown": ("ভালো প্রশ্ন, কিন্তু এই কলে আমি সেটা দেখতে পারি না। আজ আমি শুধু আপনার KYC-তে সাহায্য করতে এসেছি।",
                   "Bhalo proshno, kintu ei call-e ami sheta dekhte pari na. Aaj ami shudhu apnar KYC-te shahajyo korte eshechhi."),
}

NUMBERS = number_table("""
0 শূন্য shunyo
1 এক
2 দুই
3 তিন
4 চার
5 পাঁচ
6 ছয় chhoy
7 সাত
8 আট
9 নয়
10 দশ
11 এগারো egaro
12 বারো
13 তেরো
14 চোদ্দ chodda
15 পনেরো ponero
16 ষোলো sholo
17 সতেরো shotero
18 আঠারো atharo
19 উনিশ unish
20 কুড়ি kuri
21 একুশ ekush
22 বাইশ baish
23 তেইশ teish
24 চব্বিশ chobbish
25 পঁচিশ pochish
26 ছাব্বিশ chhabbish
27 সাতাশ shatash
28 আঠাশ athash
29 উনত্রিশ unotrish
30 তিরিশ tirish
31 একত্রিশ ektrish
32 বত্রিশ botrish
33 তেত্রিশ tetrish
34 চৌত্রিশ choutrish
35 পঁয়ত্রিশ poytrish
36 ছত্রিশ chhotrish
37 সাঁইত্রিশ shaitrish
38 আটত্রিশ attrish
39 উনচল্লিশ unochollish
40 চল্লিশ chollish
41 একচল্লিশ ekchollish
42 বিয়াল্লিশ biyallish
43 তেতাল্লিশ tetallish
44 চুয়াল্লিশ chuyallish
45 পঁয়তাল্লিশ poytallish
46 ছেচল্লিশ chhechollish
47 সাতচল্লিশ shatchollish
48 আটচল্লিশ atchollish
49 উনপঞ্চাশ unoponchash
50 পঞ্চাশ ponchash
51 একান্ন ekanno
52 বাহান্ন bahanno
53 তিপ্পান্ন tippanno
54 চুয়ান্ন chuyanno
55 পঞ্চান্ন ponchanno
56 ছাপ্পান্ন chhappanno
57 সাতান্ন shatanno
58 আটান্ন atanno
59 উনষাট unoshat
60 ষাট shat
61 একষট্টি ekshotti
62 বাষট্টি bashotti
63 তেষট্টি teshotti
64 চৌষট্টি choushotti
65 পঁয়ষট্টি poyshotti
66 ছেষট্টি chheshotti
67 সাতষট্টি shatshotti
68 আটষট্টি atshotti
69 উনসত্তর unoshottor
70 সত্তর shottor
71 একাত্তর ekattor
72 বাহাত্তর bahattor
73 তিয়াত্তর tiyattor
74 চুয়াত্তর chuyattor
75 পঁচাত্তর pochattor
76 ছিয়াত্তর chhiyattor
77 সাতাত্তর shatattor
78 আটাত্তর atattor
79 উনআশি unoashi
80 আশি ashi
81 একাশি ekashi
82 বিরাশি birashi
83 তিরাশি tirashi
84 চুরাশি churashi
85 পঁচাশি pochashi
86 ছিয়াশি chhiyashi
87 সাতাশি shatashi
88 অষ্টআশি oshtoashi
89 উননব্বই unonobboi
90 নব্বই nobboi
91 একানব্বই ekanobboi
92 বিরানব্বই biranobboi
93 তিরানব্বই tiranobboi
94 চুরানব্বই churanobboi
95 পঁচানব্বই pochanobboi
96 ছিয়ানব্বই chhiyanobboi
97 সাতানব্বই shatanobboi
98 আটানব্বই atanobboi
99 নিরানব্বই niranobboi
""")
NUMBERS.update({"বিশ": 20, "চৌদ্দ": 14, "ছ": 6, "চোদ্দো": 14, "আটাশি": 88})
# Years: "উনিশশো আটাত্তর" (19-hundred 78).
HUNDREDS = {"একশো": 100, "দুশো": 200, "তিনশো": 300, "চারশো": 400, "পাঁচশো": 500, "ছশো": 600, "সাতশো": 700,
            "আটশো": 800, "নশো": 900, "উনিশশো": 1900, "unishsho": 1900}
SCALE_100 = {"শো", "শ", "শত"}
SCALE_1000 = {"হাজার"}

WORDS = {
    "yes": {"হ্যাঁ", "হ্যা", "হাঁ", "ঠিক", "নিশ্চয়ই", "অবশ্যই", "চলুন", "hyan", "hya", "obosshoi", "nishchoy"},
    "no": {"না", "নাহ", "নয়", "ভুল", "bhul", "noy"},
    "stop": {"বন্ধ", "থামুন", "থামান", "রাখছি", "bondho", "thamun"},
    "stop_ok": {"করুন", "এই", "এখন", "korun", "ekhon"},
    "human": {"মানুষ", "মানুষের", "কর্মী", "কর্মীর", "অফিসার", "manush", "kormi"},
    "human_prefix": ("মানুষ", "কর্মী"),
    "repeat": {"কী", "আবার", "abar"},
    "lang_name": {"bengali", "bangla", "বাংলা", "বাংলায়", "বাঙালি", "बंगाली", "बांग्ला", "ಬಂಗಾಳಿ", "வங்காளம்", "బెంగాలీ"},
    "lang_prefix": "বাংল",
    "hints": {"ami", "amar", "apni", "apnar", "achhe", "nei", "bolchhi", "korun", "hyan", "bhalo"},
    "later": {"পরে", "কাল", "সন্ধ্যায়", "pore"},
    "busy_word": {"ব্যস্ত", "byasto"},
    "call_words": {"করুন", "korun"},
    "helper": {"ছেলে", "মেয়ে", "স্ত্রী", "স্বামী", "ভাই", "বোন", "বাবা", "মা", "chhele", "meye", "bon"},
    "backchannel": {"হুঁ", "হুম", "আচ্ছা", "ঠিক", "হ্যাঁ"},
    "continue": {"চালিয়ে", "এগোন", "এগিয়ে", "বলুন", "chaliye", "egiye", "bolun"},
    "q_any": {"কী", "কি", "কেন", "কখন", "কে", "কেমন", "কোথায়", "কত", "কিসের", "keno", "kokhon", "kothay", "koto", "kemon"},
    "q_verbs": {"করবেন", "আসবেন", "korben", "asben"},
    "bot": {"রোবট", "যন্ত্র"},
    "who": {"কে"},
    "purpose": {"কেন", "কিসের", "keno"},
    "safety": {"প্রতারণা", "জালিয়াতি", "protarona"},
    "again": {"কাল", "আবার", "পরে", "abar", "pore"},
    "come": {"আসবেন", "asben"},
    "time": {"সময়", "মিনিট", "somoy"},
    "how_much": {"কত", "কতক্ষণ", "koto"},
    "wait": {"দাঁড়ান", "দাঁড়াও", "অপেক্ষা", "darun"},
    "slow": {"আস্তে", "ধীরে", "ধীরে-ধীরে", "aste", "dhire"},
    "you": {"আপনি", "তুমি", "apni"},
    "lead_fillers": {"আমার", "নাম", "ঠিকানা", "amar", "thikana"},
    "trail_fillers": {"আছে"},
    "loans": {"কল": "call", "ডিটেলস": "details", "ডিটেইলস": "details", "ওকে": "ok", "ইয়েস": "yes", "নো": "no",
              "মেসেজ": "message", "কোড": "code", "ফ্রড": "fraud", "টাইম": "time", "ব্যাংক": "bank", "ব্যাঙ্ক": "bank",
              "বিজি": "busy", "ওয়েট": "wait", "সরি": "sorry", "প্লিজ": "please", "কাট": "cut", "থ্যাংকস": "thanks",
              "ফোন": "phone", "নম্বর": "number", "ডেটা": "data", "ব্রাঞ্চ": "branch", "কন্টিনিউ": "continue",
              "কেওয়াইসি": "kyc", "এসএমএস": "sms", "হ্যালো": "hello"},
    "angry": {"বিরক্ত", "বিরক্তিকর", "রাগ", "ঝামেলা", "birokto"},
    "worried": {"ভয়", "প্রতারণা", "bhoy"},
    "confused": {"বুঝতে", "বুঝলাম", "bujhte"},
    "confused_always": {"বুঝিনি"},
    "busy": {"তাড়া", "তাড়াতাড়ি", "গাড়ি", "ড্রাইভ", "ব্যস্ত", "taratari"},
    "sad": {"হাসপাতাল", "হাসপাতালে", "অসুস্থ", "মারা", "দুর্ঘটনা", "অপারেশন", "haspatal", "osustho"},
    "details": {"তথ্য", "বিবরণ", "tothyo"},
    "need": {"লাগবে", "দরকার", "চাই", "কী", "lagbe", "dorkar"},
    "kyc_why": {"কেন", "বাধ্যতামূলক", "দরকার"},
    "happen": {"হবে", "hobe"},
    "money": {"টাকা", "খরচ", "ফি", "চার্জ", "taka", "khoroch"},
    "fee": {"ফি", "চার্জ", "খরচ"},
    "number": set(),
    "from_where": {"কোথায়", "পেলেন", "কীভাবে", "pelen"},
    "branch": {"শাখা", "শাখায়", "অফিস"},
    "data": set(),
    "sms": set(),
    "not_come": {"আসেনি", "পাইনি", "asheni", "paini"},
    "thanks": {"ধন্যবাদ", "dhonnobad"},
    "if": {"যদি", "jodi"},
}
# Romanised Bengali number words that are English words or other languages' words.
SCOPED = {
    "numbers": {"dui": 2, "tin": 3, "char": 4, "panch": 5, "saat": 7, "aat": 8, "dosh": 10, "baro": 12, "tero": 13,
                "kuri": 20},
}
HOW_ARE_YOU = [("কেমন", "আছেন"), ("কেমন", "আছো"), ("kemon", "achhen")]
