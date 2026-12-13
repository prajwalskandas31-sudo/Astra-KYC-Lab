"""Punjabi (ਪੰਜਾਬੀ), Gurmukhi script."""

from ._table import number_table

CODE, NAME, NATIVE_NAME, SCRIPT = "pa", "Punjabi", "ਪੰਜਾਬੀ", "Gurmukhi"
LOCALE = SARVAM_CODE = "pa-IN"
REVIEW = "draft, pending native-speaker review (new)"

MONTHS = ["ਜਨਵਰੀ", "ਫ਼ਰਵਰੀ", "ਮਾਰਚ", "ਅਪ੍ਰੈਲ", "ਮਈ", "ਜੂਨ", "ਜੁਲਾਈ",
          "ਅਗਸਤ", "ਸਤੰਬਰ", "ਅਕਤੂਬਰ", "ਨਵੰਬਰ", "ਦਸੰਬਰ"]

LINES = {
    "greeting": ("ਸਤ ਸ੍ਰੀ ਅਕਾਲ {name} ਜੀ, ਮੈਂ {business} ਤੋਂ Astra ਬੋਲ ਰਹੀ ਹਾਂ।",
                 "Sat Sri Akal {name} ji, main {business} ton Astra bol rahi haan."),
    "safety_notice": ("ਤੁਹਾਡੀ ਸੁਰੱਖਿਆ ਲਈ: ਅਸੀਂ ਕਦੇ ਵੀ ਤੁਹਾਡਾ ਬੈਂਕ OTP, PIN, ਪਾਸਵਰਡ ਜਾਂ ਪੂਰਾ ਕਾਰਡ ਨੰਬਰ ਨਹੀਂ ਪੁੱਛਾਂਗੇ। "
                      "ਅਸੀਂ ਸਿਰਫ਼ ਉਹ {business} ਕਾਲ ਕੋਡ ਪੁੱਛਾਂਗੇ ਜੋ ਅਸੀਂ ਇਸ ਕਾਲ ਦੌਰਾਨ ਭੇਜਾਂਗੇ। "
                      "ਤੁਸੀਂ ਕਿਸੇ ਵੀ ਵੇਲੇ ਫ਼ੋਨ ਕੱਟ ਕੇ ਸਾਡੇ SMS ਵਾਲੇ ਨੰਬਰ 'ਤੇ ਵਾਪਸ ਕਾਲ ਕਰ ਸਕਦੇ ਹੋ, ਜਾਂ ਕਿਸੇ ਬੰਦੇ ਨਾਲ ਗੱਲ ਕਰਨ ਲਈ ਕਹਿ ਸਕਦੇ ਹੋ।",
                      "Tuhadi surakhia layi: asin kade vi tuhada bank OTP, PIN, password ja poora card number nahin puchhange. "
                      "Asin sirf uh {business} call code puchhange jo asin is call dauraan bhejange. "
                      "Tusin kise vi vele phone katt ke saade SMS vaale number te vaapas call kar sakde ho, ja kise bande naal gall karan layi keh sakde ho."),
    "privacy_notice": ("ਇਹ ਕਾਲ ਰਿਕਾਰਡ ਹੋ ਰਹੀ ਹੈ। ਮਕਸਦ: {business} ਲਈ ਤੁਹਾਡੇ KYC ਵੇਰਵਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਕਰਨਾ। "
                       "ਅਸੀਂ ਰਿਕਾਰਡਿੰਗ {retention} ਦਿਨ ਰੱਖਾਂਗੇ, ਫਿਰ ਮਿਟਾ ਦੇਵਾਂਗੇ। "
                       "ਸ਼ਿਕਾਇਤ ਲਈ ਸਾਡੇ ਸ਼ਿਕਾਇਤ ਅਧਿਕਾਰੀ ਨਾਲ {grievance} 'ਤੇ ਸੰਪਰਕ ਕਰੋ। "
                       "ਤੁਸੀਂ ਕਿਸੇ ਵੀ ਵੇਲੇ 'ਬੰਦ ਕਰੋ' ਕਹਿ ਕੇ ਰੋਕ ਸਕਦੇ ਹੋ। ਤੁਸੀਂ 'ਹੌਲੀ ਬੋਲੋ' ਜਾਂ 'ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰੋ' ਵੀ ਕਹਿ ਸਕਦੇ ਹੋ।",
                       "Ih call record ho rahi hai. Maksad: {business} layi tuhade KYC vervian di pushti karna. "
                       "Asin recording {retention} din rakhange, phir mita devange. "
                       "Shikayat layi saade shikayat adhikari naal {grievance} te sampark karo. "
                       "Tusin kise vi vele 'band karo' keh ke rok sakde ho. Tusin 'hauli bolo' ja 'baad vich call karo' vi keh sakde ho."),
    "consent_ask": ("ਕੀ ਤੁਸੀਂ ਇਸ ਰਿਕਾਰਡ ਹੋ ਰਹੀ ਕਾਲ ਨੂੰ ਜਾਰੀ ਰੱਖਣ ਲਈ ਸਹਿਮਤ ਹੋ? ਕਿਰਪਾ ਕਰਕੇ ਹਾਂ ਜਾਂ ਨਹੀਂ ਕਹੋ।",
                    "Ki tusin is record ho rahi call nu jaari rakhan layi sehmat ho? Kirpa karke haan ja nahin kaho."),
    "helper_ask": ("ਜੇ ਕੋਈ ਤੁਹਾਡੀ ਮਦਦ ਕਰ ਰਿਹਾ ਹੈ, ਤਾਂ ਅਸੀਂ ਇਹ ਤੁਹਾਡੇ ਰਿਕਾਰਡ ਵਿੱਚ ਲਿਖਦੇ ਹਾਂ। ਕੀ ਇਸ ਕਾਲ 'ਤੇ ਪਰਿਵਾਰ ਦਾ ਕੋਈ ਜੀਅ ਤੁਹਾਡੀ ਮਦਦ ਕਰ ਰਿਹਾ ਹੈ?",
                   "Je koi tuhaadi madad kar riha hai, taan asin eh tuhaade record vich likhde haan. Ki is call te parivaar da koi jee tuhadi madad kar riha hai?"),
    "helper_noted": ("ਧੰਨਵਾਦ। ਮਦਦ ਕਰਨ ਵਾਲੇ ਕਾਲ 'ਤੇ ਰਹਿ ਸਕਦੇ ਹਨ, ਪਰ ਜਵਾਬ {name} ਜੀ ਨੂੰ ਆਪ ਦੇਣੇ ਪੈਣਗੇ। "
                     "ਅਸੀਂ {name} ਜੀ ਦੇ ਰਜਿਸਟਰਡ ਫ਼ੋਨ 'ਤੇ ਇੱਕ ਕੋਡ ਵੀ ਭੇਜਾਂਗੇ।",
                     "Dhanvaad. Madad karan vaale call te reh sakde han, par javaab {name} ji nu aap dene painge. "
                     "Asin {name} ji de registered phone te ikk code vi bhejange."),
    "progress_start": ("ਹੁਣ ਕੁਝ ਛੋਟੀਆਂ ਜਾਂਚਾਂ, ਲਗਭਗ ਦੋ ਮਿੰਟ ਲੱਗਣਗੇ।", "Hun kujh chhotiyan jaanchan, lagbhag do mint lagange."),
    "last_one": ("ਆਖ਼ਰੀ ਸਵਾਲ।", "Aakhri sawaal."),
    "yesno_only": ("ਕਿਰਪਾ ਕਰਕੇ ਸਿਰਫ਼ ਹਾਂ ਜਾਂ ਨਹੀਂ ਕਹੋ।", "Kirpa karke sirf haan ja nahin kaho."),
    "refused": ("ਕੋਈ ਗੱਲ ਨਹੀਂ, ਅਸੀਂ ਅੱਗੇ ਨਹੀਂ ਵਧਾਂਗੇ। ਤੁਹਾਡੇ ਸਮੇਂ ਲਈ ਧੰਨਵਾਦ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                "Koi gall nahin, asin agge nahin vadhange. Tuhade samen layi dhanvaad. Sat Sri Akal."),
    "stopped": ("ਠੀਕ ਹੈ, ਮੈਂ ਕਾਲ ਬੰਦ ਕਰ ਦਿੱਤੀ ਹੈ। ਹੁਣ ਮੈਂ ਕੁਝ ਨਹੀਂ ਪੁੱਛਾਂਗੀ। ਧੰਨਵਾਦ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                "Theek hai, main call band kar ditti hai. Hun main kujh nahin puchhangi. Dhanvaad. Sat Sri Akal."),
    "callback_ok": ("ਕੋਈ ਗੱਲ ਨਹੀਂ। ਅਸੀਂ ਤੁਹਾਨੂੰ ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰਾਂਗੇ। ਧੰਨਵਾਦ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                    "Koi gall nahin. Asin tuhanu baad vich call karange. Dhanvaad. Sat Sri Akal."),
    "slower_ok": ("ਜ਼ਰੂਰ, ਮੈਂ ਹੌਲੀ ਬੋਲਾਂਗੀ।", "Zaroor, main hauli bolangi."),
    "thanks": ("ਧੰਨਵਾਦ।", "Dhanvaad."),
    "astra_id_notice": ("ਲੋੜ ਪੈਣ ਤੇ, ਅਸੀਂ ਤੁਹਾਡੀ 4 ਅੰਕਾਂ ਵਾਲੀ Astra ID ਵੀ ਪੁੱਛ ਸਕਦੇ ਹਾਂ। ਇਹ ਤੁਹਾਡੀ ਸ਼ਾਖਾ ਨੇ ਤੁਹਾਨੂੰ ਖੁਦ, ਪਰਚੀ ਜਾਂ ਪਾਸਬੁੱਕ ਦੀ ਮੋਹਰ ਉੱਤੇ ਦਿੱਤੀ ਹੈ। ਅਸੀਂ ਇਸਨੂੰ ਕਦੇ ਵੀ SMS ਰਾਹੀਂ ਨਹੀਂ ਭੇਜਦੇ, ਅਤੇ ਇਹ ਬੈਂਕ OTP ਨਹੀਂ ਹੈ।", "Lod pain te, asin tuhadi 4 ankan wali Astra ID vi puchh sakde haan. Ih tuhadi shakha ne tuhanu khud, parchi jaan passbook di mohar utte ditti hai. Asin isnu kade vi SMS raahin nahin bhejde, ate ih bank OTP nahin hai."),
    "astra_id_ask": ("ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ 4 ਅੰਕਾਂ ਵਾਲੀ Astra ID ਦੱਸੋ। ਇਹ ਤੁਹਾਡੀ ਸ਼ਾਖਾ ਦੀ ਪਰਚੀ ਜਾਂ ਪਾਸਬੁੱਕ ਦੀ ਮੋਹਰ ਉੱਤੇ ਹੈ।", "Kirpa karke apni 4 ankan wali Astra ID dasso. Ih tuhadi shakha di parchi jaan passbook di mohar utte hai."),
    "astra_id_ask_extra": ("ਵਾਧੂ ਸੁਰੱਖਿਆ ਲਈ, ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ ਸ਼ਾਖਾ ਦੀ ਪਰਚੀ ਵਾਲੀ 4 ਅੰਕਾਂ ਦੀ Astra ID ਵੀ ਦੱਸੋ।", "Vadhu surakhya layi, kirpa karke apni shakha di parchi wali 4 ankan di Astra ID vi dasso."),
    "astra_id_rephrase": ("ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ Astra ID ਦੇ 4 ਅੰਕ ਇੱਕ-ਇੱਕ ਕਰਕੇ ਦੱਸੋ।", "Kirpa karke apni Astra ID de 4 ank ikk-ikk karke dasso."),
    "astra_id_wrong": ("ਇਹ Astra ID ਸਾਡੇ ਰਿਕਾਰਡ ਨਾਲ ਮੇਲ ਨਹੀਂ ਖਾਂਦੀ। ਕਿਰਪਾ ਕਰਕੇ ਪਰਚੀ ਵੇਖ ਕੇ ਇੱਕ ਵਾਰ ਫਿਰ ਦੱਸੋ।", "Ih Astra ID sade record naal mel nahin khaandi. Kirpa karke parchi vekh ke ikk vaar phir dasso."),
    "astra_id_ok": ("ਧੰਨਵਾਦ, ਤੁਹਾਡੀ Astra ID ਮੇਲ ਖਾਂਦੀ ਹੈ।", "Dhannvaad, tuhadi Astra ID mel khaandi hai."),
    "astra_id_none": ("ਕੋਈ ਗੱਲ ਨਹੀਂ।", "Koi gall nahin."),
    "dob_ask": ("ਇਹ ਪੱਕਾ ਕਰਨ ਲਈ ਕਿ ਇਹ ਤੁਸੀਂ ਹੀ ਹੋ, ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ ਜਨਮ ਤਾਰੀਖ਼ ਦੱਸੋ। ਜਿਵੇਂ: 03 ਜੂਨ 2000।",
                "Ih pakka karan layi ki ih tusin hi ho, kirpa karke aapni janam taarikh dasso. Jiven: 03 June 2000."),
    "dob_rephrase": ("ਜਨਮ ਤਾਰੀਖ਼ ਇਸ ਤਰ੍ਹਾਂ ਦੱਸੋ: 03 ਜੂਨ 2000।", "Janam taarikh is tarah dasso: 03 June 2000."),
    "dob_options": ("ਸਿਰਫ਼ ਅੰਕ ਦੱਸੋ: ਪਹਿਲਾਂ ਦਿਨ, ਫਿਰ ਮਹੀਨਾ, ਫਿਰ ਸਾਲ।", "Sirf ank dasso: pehlan din, phir mahina, phir saal."),
    "heard": ("ਮੈਂ ਸੁਣਿਆ: {value}।", "Main suneya: {value}."),
    "match": ("ਇਹ ਸਾਡੇ ਰਿਕਾਰਡ ਨਾਲ ਮਿਲਦਾ ਹੈ।", "Ih saade record naal milda hai."),
    "no_match": ("ਇਹ ਸਾਡੇ ਰਿਕਾਰਡ ਨਾਲ ਨਹੀਂ ਮਿਲਦਾ।", "Ih saade record naal nahin milda."),
    "pan_ask": ("ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੇ PAN ਕਾਰਡ ਦੇ ਆਖ਼ਰੀ ਚਾਰ ਅੰਕ ਦੱਸੋ।", "Kirpa karke aapne PAN card de aakhri chaar ank dasso."),
    "pan_rephrase": ("ਕਿਰਪਾ ਕਰਕੇ PAN ਕਾਰਡ ਦੇ ਚਾਰ ਅੰਕ ਇੱਕ-ਇੱਕ ਕਰਕੇ ਦੱਸੋ।", "Kirpa karke PAN card de chaar ank ikk-ikk karke dasso."),
    "pan_options": ("ਸਿਰਫ਼ ਚਾਰ ਅੰਕ ਦੱਸੋ, ਜਿਵੇਂ: 1, 2, 3, 4।", "Sirf chaar ank dasso, jiven: 1, 2, 3, 4."),
    "otp_ask": ("ਮੈਂ ਹੁਣੇ ਤੁਹਾਡੇ ਰਜਿਸਟਰਡ ਮੋਬਾਈਲ ਨੰਬਰ 'ਤੇ {business} ਵੱਲੋਂ 4 ਅੰਕਾਂ ਵਾਲੇ ਕਾਲ ਕੋਡ ਨਾਲ ਇੱਕ SMS ਭੇਜਿਆ ਹੈ। "
                "ਕਿਰਪਾ ਕਰਕੇ ਉਹ 4 ਅੰਕ ਮੈਨੂੰ ਪੜ੍ਹ ਕੇ ਸੁਣਾਓ।",
                "Main hune tuhade registered mobile number te {business} vallon 4 ankan vaale call code naal ikk SMS bhejeya hai. "
                "Kirpa karke uh 4 ank mainu padh ke sunao."),
    "otp_rephrase": ("ਕਿਰਪਾ ਕਰਕੇ {business} ਦਾ SMS ਖੋਲ੍ਹੋ ਅਤੇ 4 ਅੰਕ ਇੱਕ-ਇੱਕ ਕਰਕੇ ਪੜ੍ਹੋ।",
                     "Kirpa karke {business} da SMS kholho ate 4 ank ikk-ikk karke padho."),
    "otp_ok": ("ਧੰਨਵਾਦ, ਕੋਡ ਸਹੀ ਹੈ।", "Dhanvaad, code sahi hai."),
    "otp_wrong": ("ਇਹ ਕੋਡ ਸਹੀ ਨਹੀਂ ਹੈ।", "Ih code sahi nahin hai."),
    "otp_unavailable": ("ਮੈਂ ਇਸ ਵੇਲੇ SMS ਕੋਡ ਨਹੀਂ ਭੇਜ ਸਕੀ, ਇਸ ਲਈ ਸਾਡਾ ਕੋਈ ਕਰਮਚਾਰੀ ਇਹ ਕਾਲ ਦੁਬਾਰਾ ਜਾਂਚੇਗਾ।",
                        "Main is vele SMS code nahin bhej saki, is layi saada koi karamchari ih call dubaara jaanchega."),
    "verify_failed": ("ਮਾਫ਼ ਕਰਨਾ, ਮੈਂ ਤੁਹਾਡੀ ਪਛਾਣ ਪੱਕੀ ਨਹੀਂ ਕਰ ਸਕੀ। {business} ਦਾ ਕੋਈ ਕਰਮਚਾਰੀ ਤੁਹਾਨੂੰ ਵਾਪਸ ਕਾਲ ਕਰੇਗਾ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                      "Maaf karna, main tuhadi pachhaan pakki nahin kar saki. {business} da koi karamchari tuhanu vaapas call karega. Sat Sri Akal."),
    "confirm_name": ("ਸਾਡੇ ਰਿਕਾਰਡ ਵਿੱਚ ਤੁਹਾਡਾ ਨਾਮ {value} ਹੈ। ਕੀ ਇਹ ਸਹੀ ਹੈ?",
                     "Saade record vich tuhada naam {value} hai. Ki ih sahi hai?"),
    "confirm_address": ("ਸਾਡੇ ਰਿਕਾਰਡ ਵਿੱਚ ਤੁਹਾਡਾ ਪਤਾ {value} ਹੈ। ਕੀ ਇਹ ਸਹੀ ਹੈ?",
                        "Saade record vich tuhada pata {value} hai. Ki ih sahi hai?"),
    "ask_correct_name": ("ਠੀਕ ਹੈ। ਕਿਰਪਾ ਕਰਕੇ ਆਪਣਾ ਸਹੀ ਨਾਮ ਦੱਸੋ।", "Theek hai. Kirpa karke aapna sahi naam dasso."),
    "ask_correct_address": ("ਠੀਕ ਹੈ। ਕਿਰਪਾ ਕਰਕੇ ਆਪਣਾ ਸਹੀ ਪਤਾ ਦੱਸੋ।", "Theek hai. Kirpa karke aapna sahi pata dasso."),
    "correction_repeat": ("ਮੈਂ ਸੁਣਿਆ: {value}। ਕੀ ਇਹ ਸਹੀ ਹੈ?", "Main suneya: {value}. Ki ih sahi hai?"),
    "correction_saved": ("ਧੰਨਵਾਦ, ਮੈਂ ਇਹ ਸਾਡੇ ਕਰਮਚਾਰੀਆਂ ਲਈ ਅੱਪਡੇਟ ਕਰਨ ਵਾਸਤੇ ਨੋਟ ਕਰ ਲਿਆ ਹੈ।",
                         "Dhanvaad, main ih saade karamchariaan layi update karan vaaste note kar leya hai."),
    "closing_ok": ("ਤੁਹਾਡੇ ਸਾਰੇ ਵੇਰਵਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਹੋ ਗਈ ਹੈ। ਧੰਨਵਾਦ, {name} ਜੀ। ਤੁਹਾਡਾ ਦਿਨ ਵਧੀਆ ਰਹੇ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                   "Tuhade saare vervian di pushti ho gayi hai. Dhanvaad, {name} ji. Tuhada din vadhia rahe. Sat Sri Akal."),
    "closing_corrections": ("ਧੰਨਵਾਦ, {name} ਜੀ। ਤੁਹਾਡੇ ਵੇਰਵਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਹੋ ਗਈ ਹੈ, ਅਤੇ ਤੁਹਾਡੀ ਸੋਧ ਸਾਡੇ ਕਰਮਚਾਰੀ ਦੇਖਣਗੇ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                            "Dhanvaad, {name} ji. Tuhade vervian di pushti ho gayi hai, ate tuhadi sodh saade karamchari dekhange. Sat Sri Akal."),
    "handoff": ("ਜ਼ਰੂਰ। ਮੈਂ {business} ਦੇ ਕਿਸੇ ਕਰਮਚਾਰੀ ਨੂੰ ਤੁਹਾਨੂੰ ਕਾਲ ਕਰਨ ਲਈ ਕਹਾਂਗੀ। ਧੰਨਵਾਦ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                "Zaroor. Main {business} de kise karamchari nu tuhanu call karan layi kahangi. Dhanvaad. Sat Sri Akal."),
    "too_many": ("ਮਾਫ਼ ਕਰਨਾ, ਮੈਨੂੰ ਸਮਝਣ ਵਿੱਚ ਮੁਸ਼ਕਲ ਹੋ ਰਹੀ ਹੈ। ਕੋਈ ਕਰਮਚਾਰੀ ਤੁਹਾਨੂੰ ਵਾਪਸ ਕਾਲ ਕਰੇਗਾ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                 "Maaf karna, mainu samjhan vich mushkal ho rahi hai. Koi karamchari tuhanu vaapas call karega. Sat Sri Akal."),
    "sorry_hear": ("ਮਾਫ਼ ਕਰਨਾ, ਮੈਂ ਸੁਣ ਨਹੀਂ ਸਕੀ। ਕੀ ਤੁਸੀਂ ਦੁਬਾਰਾ ਦੱਸ ਸਕਦੇ ਹੋ?", "Maaf karna, main sun nahin saki. Ki tusin dubaara dass sakde ho?"),
    "no_answer_end": ("ਮੈਨੂੰ ਅਜੇ ਵੀ ਤੁਹਾਡੀ ਆਵਾਜ਼ ਨਹੀਂ ਆ ਰਹੀ। ਅਸੀਂ ਬਾਅਦ ਵਿੱਚ ਦੁਬਾਰਾ ਕਾਲ ਕਰਾਂਗੇ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ।",
                      "Mainu aje vi tuhadi aavaaz nahin aa rahi. Asin baad vich dubaara call karange. Sat Sri Akal."),
    "unclear": ("ਮਾਫ਼ ਕਰਨਾ, ਮੈਨੂੰ ਸਮਝ ਨਹੀਂ ਆਇਆ।", "Maaf karna, mainu samajh nahin aaya."),
    "lang_offer": ("ਜੇ ਤੁਸੀਂ ਕਿਸੇ ਹੋਰ ਭਾਸ਼ਾ ਵਿੱਚ ਗੱਲ ਕਰਨੀ ਚਾਹੋ, ਤਾਂ ਬੱਸ ਉਸ ਭਾਸ਼ਾ ਦਾ ਨਾਮ ਦੱਸੋ।", "Je tusin kise hor bhasha vich gall karni chaho, taan bass us bhasha da naam dasso."),
    "lang_switched": ("ਜ਼ਰੂਰ, ਆਪਾਂ ਪੰਜਾਬੀ ਵਿੱਚ ਗੱਲ ਕਰਦੇ ਹਾਂ।", "Zaroor, aapan Punjabi vich gall karde haan."),
    "resume_bridge": ("ਜਿੱਥੇ ਮੈਂ ਰੁਕੀ ਸੀ, ਉੱਥੋਂ ਅੱਗੇ:", "Jitthe main ruki si, utthon agge:"),
    "continue_check": ("ਕੀ ਆਪਾਂ ਅੱਗੇ ਚੱਲੀਏ?", "Ki aapan agge challiye?"),
    "finish_notice_first": ("ਇੱਕ ਮਿੰਟ, ਪਹਿਲਾਂ ਮੈਂ ਸੂਚਨਾ ਪੂਰੀ ਕਰ ਲਵਾਂ।", "Ikk minute, pehlan main soochna poori kar lavan."),
    "side_future_call": ("ਹਾਂ, ਜੇ ਤੁਸੀਂ ਚਾਹੋ ਤਾਂ ਅਸੀਂ ਦੁਬਾਰਾ ਕਾਲ ਕਰ ਸਕਦੇ ਹਾਂ। ਕਿਸੇ ਵੀ ਵੇਲੇ 'ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰੋ' ਕਹਿ ਦਿਓ।",
                         "Haan, je tusin chaho taan asin dubaara call kar sakde haan. Kise vi vele 'baad vich call karo' keh deo."),
    "side_purpose": ("ਇਹ ਕਾਲ ਸਿਰਫ਼ {business} ਲਈ ਤੁਹਾਡੇ KYC ਵੇਰਵਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਕਰਨ ਲਈ ਹੈ। "
                     "ਅਸੀਂ ਕਦੇ ਵੀ ਤੁਹਾਡਾ ਬੈਂਕ OTP, PIN ਜਾਂ ਪਾਸਵਰਡ ਨਹੀਂ ਪੁੱਛਾਂਗੇ।",
                     "Ih call sirf {business} layi tuhade KYC vervian di pushti karan layi hai. "
                     "Asin kade vi tuhada bank OTP, PIN ja password nahin puchhange."),
    "side_identity": ("ਮੈਂ Astra ਹਾਂ, {business} ਦੀ ਆਟੋਮੈਟਿਕ ਆਵਾਜ਼ ਸਹਾਇਕ। ਤੁਸੀਂ ਕਿਸੇ ਵੀ ਵੇਲੇ ਕਿਸੇ ਬੰਦੇ ਨਾਲ ਗੱਲ ਕਰਨ ਲਈ ਕਹਿ ਸਕਦੇ ਹੋ।",
                      "Main Astra haan, {business} di automatic aavaaz sahaaik. Tusin kise vi vele kise bande naal gall karan layi keh sakde ho."),
    "side_how_long": ("ਇਸ ਵਿੱਚ ਲਗਭਗ ਦੋ ਮਿੰਟ ਲੱਗਣਗੇ।", "Is vich lagbhag do minute lagange."),
    "side_wait": ("ਜ਼ਰੂਰ, ਆਰਾਮ ਨਾਲ। ਜਦੋਂ ਤਿਆਰ ਹੋਵੋ ਤਾਂ 'ਅੱਗੇ ਚੱਲੋ' ਕਹਿ ਦਿਓ।",
                  "Zaroor, aaraam naal. Jadon tiaar hovo taan 'agge challo' keh deo."),
    "side_other": ("ਇਸ ਕਾਲ 'ਤੇ ਮੈਂ ਸਿਰਫ਼ ਤੁਹਾਡੇ KYC ਵੇਰਵਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਵਿੱਚ ਮਦਦ ਕਰ ਸਕਦੀ ਹਾਂ। "
                   "ਕਿਸੇ ਹੋਰ ਗੱਲ ਲਈ ਤੁਸੀਂ ਕਿਸੇ ਬੰਦੇ ਨਾਲ ਗੱਲ ਕਰਨ ਲਈ ਕਹਿ ਸਕਦੇ ਹੋ।",
                   "Is call te main sirf tuhade KYC vervian di pushti vich madad kar sakdi haan. "
                   "Kise hor gall layi tusin kise bande naal gall karan layi keh sakde ho."),
    "resume_declined": ("ਕੋਈ ਗੱਲ ਨਹੀਂ। ਕੀ ਅਸੀਂ ਤੁਹਾਨੂੰ ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰੀਏ?", "Koi gall nahin. Ki asin tuhanu baad vich call kariye?"),
    "emp_angry": ("ਤਕਲੀਫ਼ ਲਈ ਸੱਚਮੁੱਚ ਮਾਫ਼ੀ। ਮੈਂ ਇਹ ਛੇਤੀ ਮੁਕਾ ਦਿਆਂਗੀ।", "Takleef layi sachmuch maafi. Main ih chheti muka diangi."),
    "emp_worried": ("ਮੈਂ ਪੂਰੀ ਤਰ੍ਹਾਂ ਸਮਝਦੀ ਹਾਂ। ਇਹੋ ਜਿਹੀਆਂ ਕਾਲਾਂ 'ਤੇ ਸਾਵਧਾਨ ਰਹਿਣਾ ਚੰਗਾ ਹੈ।",
                    "Main poori tarah samajhdi haan. Iho jihiaan callan te saavdhaan rehna changa hai."),
    "emp_confused": ("ਕੋਈ ਗੱਲ ਨਹੀਂ, ਮੈਂ ਸੌਖੇ ਤਰੀਕੇ ਨਾਲ ਦੱਸਦੀ ਹਾਂ।", "Koi gall nahin, main saukhe tareeke naal dassdi haan."),
    "emp_busy": ("ਜ਼ਰੂਰ, ਮੈਂ ਛੋਟੀ ਗੱਲ ਕਰਾਂਗੀ।", "Zaroor, main chhoti gall karangi."),
    "emp_sad": ("ਇਹ ਸੁਣ ਕੇ ਬਹੁਤ ਦੁੱਖ ਹੋਇਆ। ਆਪਾਂ ਇਹ ਕਿਸੇ ਹੋਰ ਵੇਲੇ ਕਰ ਸਕਦੇ ਹਾਂ। ਕੀ ਮੈਂ ਤੁਹਾਨੂੰ ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰਾਂ?",
                "Ih sun ke bahut dukh hoya. Aapan ih kise hor vele kar sakde haan. Ki main tuhanu baad vich call karan?"),
    "still_there": ("ਕੀ ਤੁਸੀਂ ਲਾਈਨ 'ਤੇ ਹੋ? ਆਰਾਮ ਨਾਲ ਦੱਸੋ, ਮੈਂ ਸੁਣ ਰਹੀ ਹਾਂ।", "Ki tusin line te ho? Aaraam naal dasso, main sun rahi haan."),
    "options_offer": ("ਮੈਂ ਤੁਹਾਡੀ ਠੀਕ ਤਰ੍ਹਾਂ ਮਦਦ ਕਰਨਾ ਚਾਹੁੰਦੀ ਹਾਂ। "
                      "ਆਪਾਂ KYC ਜਾਰੀ ਰੱਖ ਸਕਦੇ ਹਾਂ, ਮੈਂ ਕਿਸੇ ਕਰਮਚਾਰੀ ਨੂੰ ਤੁਹਾਨੂੰ ਕਾਲ ਕਰਨ ਲਈ ਕਹਿ ਸਕਦੀ ਹਾਂ, ਜਾਂ ਮੈਂ ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰ ਸਕਦੀ ਹਾਂ। "
                      "ਤੁਸੀਂ ਕੀ ਚਾਹੋਗੇ?",
                      "Main tuhadi theek tarah madad karna chahundi haan. "
                      "Aapan KYC jaari rakh sakde haan, main kise karamchari nu tuhanu call karan layi keh sakdi haan, ja main baad vich call kar sakdi haan. "
                      "Tusin ki chahoge?"),
    "continue_check_2": ("ਹੁਣ ਆਪਾਂ ਤੁਹਾਡੇ KYC ਵੱਲ ਵਾਪਸ ਚੱਲੀਏ?", "Hun aapan tuhade KYC vall vaapas challiye?"),
    "continue_check_3": ("ਜਿੱਥੇ ਰੁਕੇ ਸੀ, ਉੱਥੋਂ ਅੱਗੇ ਚੱਲੀਏ?", "Jitthe ruke si, utthon agge challiye?"),
    "take_your_time": ("ਕੋਈ ਗੱਲ ਨਹੀਂ, ਆਰਾਮ ਨਾਲ। ਜਦੋਂ ਤਿਆਰ ਹੋਵੋ ਤਾਂ ਬੱਸ 'ਅੱਗੇ ਚੱਲੋ' ਕਹਿ ਦਿਓ।",
                       "Koi gall nahin, aaraam naal. Jadon tiaar hovo taan bass 'agge challo' keh deo."),
    "kb_which_details": ("ਬੱਸ ਕੁਝ ਛੋਟੀਆਂ ਗੱਲਾਂ: ਤੁਹਾਡੀ ਜਨਮ ਤਾਰੀਖ਼, SMS ਰਾਹੀਂ ਭੇਜਿਆ 4 ਅੰਕਾਂ ਦਾ ਕੋਡ, ਅਤੇ ਤੁਹਾਡੇ ਨਾਮ ਤੇ ਪਤੇ ਦੀ ਜਾਂਚ। "
                         "ਹੋਰ ਕੁਝ ਨਹੀਂ, ਅਤੇ ਤੁਹਾਡੇ ਬੈਂਕ ਵੇਰਵੇ ਕਦੇ ਨਹੀਂ।",
                         "Bass kujh chhotiaan gallan: tuhadi janam taarikh, SMS raahin bhejeya 4 ankan da code, ate tuhade naam te pate di jaanch. "
                         "Hor kujh nahin, ate tuhade bank verve kade nahin."),
    "kb_why_kyc": ("KYC ਨਿਯਮਾਂ ਮੁਤਾਬਕ ਵਿੱਤੀ ਕੰਪਨੀਆਂ ਨੂੰ ਗਾਹਕਾਂ ਦੇ ਵੇਰਵੇ ਨਵੇਂ ਰੱਖਣੇ ਪੈਂਦੇ ਹਨ। "
                   "ਇਸ ਨਾਲ ਤੁਹਾਡਾ ਖਾਤਾ ਚਾਲੂ ਰਹਿੰਦਾ ਹੈ ਅਤੇ ਗਲਤ ਵਰਤੋਂ ਤੋਂ ਸੁਰੱਖਿਅਤ ਰਹਿੰਦਾ ਹੈ।",
                   "KYC niyaman mutaabak vitti companiaan nu gaahkan de verve nave rakhne painde han. "
                   "Is naal tuhada khaata chaalu rehnda hai ate galat varton ton surakhit rehnda hai."),
    "kb_if_not_done": ("ਜੇ ਵੇਰਵਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਨਾ ਹੋਈ, ਤਾਂ ਅੱਪਡੇਟ ਹੋਣ ਤੱਕ ਤੁਹਾਡਾ ਖਾਤਾ ਰੁਕ ਸਕਦਾ ਹੈ। ਹੁਣ ਇਸ ਵਿੱਚ ਸਿਰਫ਼ ਦੋ ਮਿੰਟ ਲੱਗਦੇ ਹਨ।",
                       "Je vervian di pushti na hoi, taan update hon takk tuhada khaata ruk sakda hai. Hun is vich sirf do minute lagde han."),
    "kb_cost": ("ਇਸ ਦੀ ਕੋਈ ਫ਼ੀਸ ਨਹੀਂ ਹੈ। ਇਸ ਕਾਲ 'ਤੇ ਅਸੀਂ ਕਦੇ ਵੀ ਤੁਹਾਨੂੰ ਪੈਸੇ ਦੇਣ ਲਈ ਨਹੀਂ ਕਹਾਂਗੇ।",
                "Is di koi fees nahin hai. Is call te asin kade vi tuhanu paise den layi nahin kahange."),
    "kb_number_source": ("ਇਹ ਤੁਹਾਡੇ {business} ਖਾਤੇ ਵਿੱਚ ਦਰਜ ਮੋਬਾਈਲ ਨੰਬਰ ਹੈ।", "Ih tuhade {business} khaate vich darj mobile number hai."),
    "kb_branch": ("ਹਾਂ, ਤੁਸੀਂ ਪਛਾਣ ਪੱਤਰ ਲੈ ਕੇ ਬ੍ਰਾਂਚ ਵੀ ਜਾ ਸਕਦੇ ਹੋ। ਇਹ ਕਾਲ ਸਿਰਫ਼ ਤੁਹਾਡਾ ਗੇੜਾ ਬਚਾਉਂਦੀ ਹੈ।",
                  "Haan, tusin pachhaan pattar lai ke branch vi ja sakde ho. Ih call sirf tuhada gerha bachaundi hai."),
    "kb_data_safety": ("ਤੁਹਾਡੇ ਵੇਰਵੇ ਸਿਰਫ਼ {business} ਕੋਲ ਰਹਿੰਦੇ ਹਨ, ਐਨਕ੍ਰਿਪਟ ਕਰਕੇ ਰੱਖੇ ਜਾਂਦੇ ਹਨ, ਅਤੇ ਤੈਅ ਸਮੇਂ ਬਾਅਦ ਰਿਕਾਰਡਿੰਗ ਮਿਟਾ ਦਿੱਤੀ ਜਾਂਦੀ ਹੈ।",
                       "Tuhade verve sirf {business} kol rehnde han, encrypt karke rakkhe jaande han, ate tai samen baad recording mita ditti jaandi hai."),
    "kb_sms_code": ("ਕੋਡ ਉਹ 4 ਅੰਕਾਂ ਵਾਲਾ ਨੰਬਰ ਹੈ ਜੋ ਇਸ ਕਾਲ ਦੌਰਾਨ {business} ਵੱਲੋਂ ਆਏ SMS ਵਿੱਚ ਹੈ। "
                    "ਇਹ ਸਿਰਫ਼ ਇਹ ਸਾਬਤ ਕਰਦਾ ਹੈ ਕਿ ਇਹ ਫ਼ੋਨ ਤੁਹਾਡਾ ਹੈ। ਜੇ ਅਜੇ ਨਹੀਂ ਆਇਆ, ਤਾਂ ਕਿਰਪਾ ਕਰਕੇ ਕੁਝ ਸਕਿੰਟ ਉਡੀਕ ਕਰੋ।",
                    "Code uh 4 ankan vaala number hai jo is call dauraan {business} vallon aaye SMS vich hai. "
                    "Ih sirf ih saabat karda hai ki ih phone tuhada hai. Je aje nahin aaya, taan kirpa karke kujh second udeek karo."),
    "kb_how_are_you": ("ਮੈਂ ਠੀਕ ਹਾਂ, ਪੁੱਛਣ ਲਈ ਧੰਨਵਾਦ!", "Main theek haan, puchhan layi dhanvaad!"),
    "kb_thanks": ("ਕੋਈ ਗੱਲ ਨਹੀਂ, ਖੁਸ਼ੀ ਹੋਈ!", "Koi gall nahin, khushi hoi!"),
    "kb_time": ("ਇਸ ਵੇਲੇ {value} ਵੱਜੇ ਹਨ।", "Is vele {value} vajje han."),
    "kb_unknown": ("ਚੰਗਾ ਸਵਾਲ ਹੈ, ਪਰ ਇਸ ਕਾਲ 'ਤੇ ਮੈਂ ਇਹ ਨਹੀਂ ਦੇਖ ਸਕਦੀ। ਅੱਜ ਮੈਂ ਸਿਰਫ਼ ਤੁਹਾਡੇ KYC ਵਿੱਚ ਮਦਦ ਲਈ ਹਾਂ।",
                   "Changa savaal hai, par is call te main ih nahin dekh sakdi. Ajj main sirf tuhade KYC vich madad layi haan."),
}

NUMBERS = number_table("""
0 ਸਿਫ਼ਰ
1 ਇੱਕ ਇਕ
2 ਦੋ
3 ਤਿੰਨ
4 ਚਾਰ
5 ਪੰਜ
6 ਛੇ
7 ਸੱਤ
8 ਅੱਠ
9 ਨੌਂ ਨੌ
10 ਦਸ
11 ਗਿਆਰਾਂ ਗਿਆਰਾ
12 ਬਾਰਾਂ ਬਾਰਾ
13 ਤੇਰਾਂ
14 ਚੌਦਾਂ ਚੌਦਾ
15 ਪੰਦਰਾਂ ਪੰਦਰਾ
16 ਸੋਲ਼ਾਂ ਸੋਲਾਂ
17 ਸਤਾਰਾਂ
18 ਅਠਾਰਾਂ
19 ਉੱਨੀ ਉਨੀ
20 ਵੀਹ
21 ਇੱਕੀ
22 ਬਾਈ
23 ਤੇਈ
24 ਚੌਵੀ
25 ਪੱਚੀ
26 ਛੱਬੀ
27 ਸਤਾਈ
28 ਅਠਾਈ
29 ਉਨੱਤੀ
30 ਤੀਹ
31 ਇਕੱਤੀ
32 ਬੱਤੀ
33 ਤੇਤੀ
34 ਚੌਂਤੀ
35 ਪੈਂਤੀ
36 ਛੱਤੀ
37 ਸੈਂਤੀ
38 ਅਠੱਤੀ
39 ਉਨਤਾਲੀ
40 ਚਾਲੀ
41 ਇਕਤਾਲੀ
42 ਬਿਆਲੀ
43 ਤਰਤਾਲੀ
44 ਚੁਤਾਲੀ
45 ਪੰਤਾਲੀ
46 ਛਿਆਲੀ
47 ਸੰਤਾਲੀ
48 ਅਠਤਾਲੀ
49 ਉਨੰਜਾ
50 ਪੰਜਾਹ
51 ਇਕਵੰਜਾ
52 ਬਵੰਜਾ
53 ਤਰਵੰਜਾ
54 ਚਰਵੰਜਾ
55 ਪਚਵੰਜਾ
56 ਛਪੰਜਾ
57 ਸਤਵੰਜਾ
58 ਅਠਵੰਜਾ
59 ਉਨਾਹਠ
60 ਸੱਠ
61 ਇਕਾਹਠ
62 ਬਾਹਠ
63 ਤਰੇਹਠ
64 ਚੌਂਹਠ
65 ਪੈਂਹਠ
66 ਛਿਆਹਠ
67 ਸਤਾਹਠ
68 ਅਠਾਹਠ
69 ਉਨੱਤਰ
70 ਸੱਤਰ
71 ਇਕਹੱਤਰ
72 ਬਹੱਤਰ
73 ਤਹੱਤਰ
74 ਚੌਹੱਤਰ
75 ਪਚੱਤਰ
76 ਛਿਹੱਤਰ
77 ਸਤੱਤਰ
78 ਅਠੱਤਰ
79 ਉਨਾਸੀ
80 ਅੱਸੀ
81 ਇਕਾਸੀ
82 ਬਿਆਸੀ
83 ਤਿਰਾਸੀ
84 ਚੁਰਾਸੀ
85 ਪਚਾਸੀ
86 ਛਿਆਸੀ
87 ਸਤਾਸੀ
88 ਅਠਾਸੀ
89 ਉਨਾਨਵੇਂ
90 ਨੱਬੇ
91 ਇਕਾਨਵੇਂ
92 ਬਾਨਵੇਂ
93 ਤਿਰਾਨਵੇਂ
94 ਚੁਰਾਨਵੇਂ
95 ਪਚਾਨਵੇਂ
96 ਛਿਆਨਵੇਂ
97 ਸਤਾਨਵੇਂ
98 ਅਠਾਨਵੇਂ
99 ਨੜਿੰਨਵੇਂ
""")
# Years: "ਉੱਨੀ ਸੌ ਅਠੱਤਰ" (19 x 100 + 78), "ਦੋ ਹਜ਼ਾਰ ਪੰਜ".
HUNDREDS = {"ਸੈਂਕੜਾ": 100}
SCALE_100 = {"ਸੌ"}
SCALE_1000 = {"ਹਜ਼ਾਰ", "ਹਜਾਰ"}

WORDS = {
    "yes": {"ਹਾਂ", "ਹਾਂਜੀ", "ਜੀ", "ਠੀਕ", "ਸਹੀ", "ਬਿਲਕੁਲ", "ਹਾਂ-ਜੀ", "haanji"},
    "no": {"ਨਹੀਂ", "ਨਹੀ", "ਨਾ", "ਨਾਂ", "ਗਲਤ", "ਗ਼ਲਤ", "nahin", "nai"},
    "stop": {"ਬੰਦ", "ਕੱਟੋ", "ਰੋਕੋ", "ਬੱਸ", "band"},
    "stop_ok": {"ਕਰੋ", "ਕਰ", "ਹੁਣ", "ਕਾਲ", "ਫ਼ੋਨ", "ਫੋਨ", "karo", "hun"},
    "human": {"ਬੰਦਾ", "ਬੰਦੇ", "ਇਨਸਾਨ", "ਕਰਮਚਾਰੀ", "ਅਧਿਕਾਰੀ", "ਮੁਲਾਜ਼ਮ", "ਮੁਲਾਜਮ", "banda", "bande", "mulazam"},
    "human_prefix": ("ਕਰਮਚਾਰ", "ਮੁਲਾਜ਼", "ਮੁਲਾਜ"),
    "repeat": {"ਕੀ", "ਫੇਰ", "ਫਿਰ", "ਦੁਬਾਰਾ", "pher", "dubaara"},
    "lang_name": {"punjabi", "panjabi", "ਪੰਜਾਬੀ", "ਪੰਜਾਬੀ'ਚ", "पंजाबी", "ಪಂಜಾಬಿ", "பஞ்சாபி", "పంజాబీ"},
    "lang_prefix": "ਪੰਜਾਬੀ",
    "hints": {"tusi", "tussi", "tusin", "tuhada", "tuhanu", "tuhadi", "sanu", "mainu", "menu", "kiddan", "haanji", "gall"},
    "later": {"ਬਾਅਦ", "ਫੇਰ", "ਕੱਲ੍ਹ", "ਕੱਲ", "ਸ਼ਾਮ", "baad"},
    "busy_word": {"ਰੁੱਝਿਆ", "ਰੁੱਝੀ", "ਬਿਜ਼ੀ", "rujjha", "ruchhi"},
    "call_words": {"ਕਾਲ", "ਫ਼ੋਨ", "ਫੋਨ"},
    "helper": {"ਪੁੱਤ", "ਪੁੱਤਰ", "ਧੀ", "ਕੁੜੀ", "ਮੁੰਡਾ", "ਪਤਨੀ", "ਘਰਵਾਲੀ", "ਘਰਵਾਲਾ", "ਪਤੀ", "ਭਰਾ", "ਭੈਣ", "ਬਾਪੂ", "ਮਾਂ",
               "putt", "munda", "kudi", "gharwali", "bhra", "bhain"},
    "backchannel": {"ਹਾਂ", "ਹੂੰ", "ਹਮ", "ਜੀ", "ਠੀਕ", "ਅੱਛਾ"},
    "continue": {"ਅੱਗੇ", "ਚੱਲੋ", "ਚਲੋ", "ਜਾਰੀ", "ਦੱਸੋ", "agge", "challo"},
    "q_any": {"ਕੀ", "ਕਿਉਂ", "ਕਦੋਂ", "ਕੌਣ", "ਕਿਵੇਂ", "ਕਿੱਥੇ", "ਕਿੰਨਾ", "ਕਿੰਨੀ", "ਕਿੰਨੇ", "kyon", "kadon", "kaun", "kiven", "kitthe", "kinna"},
    "q_verbs": {"ਕਰੋਗੇ", "ਆਓਗੇ", "karoge", "aaoge"},
    "bot": {"ਰੋਬੋਟ", "ਮਸ਼ੀਨ"},
    "who": {"ਕੌਣ"},
    "purpose": {"ਕਿਉਂ", "ਕਾਹਦੇ", "ਕਾਹਤੋਂ", "kaahde"},
    "safety": {"ਧੋਖਾ", "ਠੱਗੀ", "ਫਰਾਡ", "dhokha", "thaggi"},
    "again": {"ਕੱਲ੍ਹ", "ਦੁਬਾਰਾ", "ਫੇਰ", "ਬਾਅਦ"},
    "come": {"ਆਓਗੇ", "aaoge"},
    "time": {"ਸਮਾਂ", "ਟਾਈਮ", "ਮਿੰਟ", "ਵੇਲਾ", "samaan"},
    "how_much": {"ਕਿੰਨਾ", "ਕਿੰਨੀ", "ਕਿੰਨੇ", "kinna", "kinni"},
    "wait": {"ਰੁਕੋ", "ਠਹਿਰੋ", "ਉਡੀਕ", "ਮਿੰਟ", "ruko", "udeek"},
    "slow": {"ਹੌਲੀ", "ਹੌਲੀ-ਹੌਲੀ", "ਆਰਾਮ", "hauli", "holi"},
    "you": {"ਤੁਸੀਂ", "ਤੁਸੀ", "ਤੂੰ", "ਆਪ", "tusin", "tussi"},
    "lead_fillers": {"ਮੇਰਾ", "ਮੇਰੀ", "ਨਾਮ", "ਨਾਂ", "ਪਤਾ"},
    "trail_fillers": {"ਹੈ", "ਹੈਗਾ", "ਹਾਂ", "ਜੀ"},
    "loans": {"ਕਾਲ": "call", "ਡਿਟੇਲਸ": "details", "ਡੀਟੇਲਜ਼": "details", "ਓਕੇ": "ok", "ਯੈੱਸ": "yes", "ਨੋ": "no",
              "ਮੈਸੇਜ": "message", "ਕੋਡ": "code", "ਫਰਾਡ": "fraud", "ਟਾਈਮ": "time", "ਬੈਂਕ": "bank", "ਬਿਜ਼ੀ": "busy",
              "ਬਿਜੀ": "busy", "ਵੇਟ": "wait", "ਸੌਰੀ": "sorry", "ਸੋਰੀ": "sorry", "ਪਲੀਜ਼": "please", "ਕੱਟ": "cut",
              "ਥੈਂਕਸ": "thanks", "ਫ਼ੋਨ": "phone", "ਫੋਨ": "phone", "ਨੰਬਰ": "number", "ਡਾਟਾ": "data", "ਬ੍ਰਾਂਚ": "branch",
              "ਕੰਟੀਨਿਊ": "continue", "ਕੇਵਾਈਸੀ": "kyc", "ਹੈਲੋ": "hello"},
    "angry": {"ਗੁੱਸਾ", "ਤੰਗ", "ਪਰੇਸ਼ਾਨ", "ਅੱਕ", "gussa", "tang"},
    "worried": {"ਡਰ", "ਧੋਖਾ", "ਠੱਗੀ", "dar"},
    "confused": {"ਸਮਝ", "samajh"},
    "confused_always": {"ਉਲਝਣ"},
    "busy": {"ਜਲਦੀ", "ਛੇਤੀ", "ਗੱਡੀ", "ਡਰਾਈਵਿੰਗ", "ਰੁੱਝਿਆ", "chheti"},
    "sad": {"ਹਸਪਤਾਲ", "ਹਸਪਤਾਲ'ਚ", "ਬਿਮਾਰ", "ਬੀਮਾਰ", "ਗੁਜ਼ਰ", "ਹਾਦਸਾ", "ਐਕਸੀਡੈਂਟ", "ਅਪਰੇਸ਼ਨ", "hasptaal", "bimaar"},
    "details": {"ਵੇਰਵੇ", "ਵੇਰਵਾ", "ਜਾਣਕਾਰੀ", "verve", "jaankari"},
    "need": {"ਚਾਹੀਦਾ", "ਚਾਹੀਦੇ", "ਚਾਹੀਦੀ", "ਕੀ", "chahida"},
    "kyc_why": {"ਕਿਉਂ", "ਜ਼ਰੂਰੀ", "ਲਾਜ਼ਮੀ", "zaroori"},
    "happen": {"ਹੋਵੇਗਾ", "ਹੋਊ", "hovega"},
    "money": {"ਪੈਸੇ", "ਫ਼ੀਸ", "ਫੀਸ", "ਚਾਰਜ", "ਖਰਚਾ", "paise"},
    "fee": {"ਫ਼ੀਸ", "ਫੀਸ", "ਚਾਰਜ"},
    "number": set(),
    "from_where": {"ਕਿੱਥੋਂ", "ਮਿਲਿਆ", "ਕਿਵੇਂ", "kitthon", "mileya"},
    "branch": {"ਸ਼ਾਖਾ", "ਦਫ਼ਤਰ", "ਦਫਤਰ"},
    "data": set(),
    "sms": set(),
    "not_come": {"ਆਇਆ", "ਆਈ", "ਮਿਲਿਆ", "aaya"},
    "thanks": {"ਧੰਨਵਾਦ", "ਸ਼ੁਕਰੀਆ", "ਮਿਹਰਬਾਨੀ", "dhanvaad", "dhanwad", "shukriya"},
    "if": {"ਜੇ", "ਜੇਕਰ"},
}
# Romanised Punjabi numbers that Hindi spells differently.
SCOPED = {
    "numbers": {"ikk": 1, "tinn": 3, "panj": 5, "chhe": 6, "satt": 7, "atth": 8, "naun": 9, "vih": 20, "teeh": 30},
}
HOW_ARE_YOU = [("ਕੀ", "ਹਾਲ"), ("ਤੁਸੀਂ", "ਕਿਵੇਂ"), ("ਕਿੱਦਾਂ",), ("kiddan",), ("ki", "haal")]
