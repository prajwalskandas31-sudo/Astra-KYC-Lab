"""Gujarati (ગુજરાતી)."""

from ._table import number_table

CODE, NAME, NATIVE_NAME, SCRIPT = "gu", "Gujarati", "ગુજરાતી", "Gujarati"
LOCALE = SARVAM_CODE = "gu-IN"
REVIEW = "draft, pending native-speaker review (new)"

MONTHS = ["જાન્યુઆરી", "ફેબ્રુઆરી", "માર્ચ", "એપ્રિલ", "મે", "જૂન", "જુલાઈ",
          "ઑગસ્ટ", "સપ્ટેમ્બર", "ઑક્ટોબર", "નવેમ્બર", "ડિસેમ્બર"]

LINES = {
    "greeting": ("નમસ્તે {name}, હું {business} તરફથી Astra બોલું છું.", "Namaste {name}, hu {business} taraf thi Astra bolu chhu."),
    "safety_notice": ("તમારી સુરક્ષા માટે: અમે ક્યારેય બેંક OTP, PIN, પાસવર્ડ કે આખો કાર્ડ નંબર નહીં માંગીએ. "
                      "અમે ફક્ત આ કૉલ દરમિયાન મોકલેલો {business} કૉલ કોડ જ પૂછીશું. "
                      "તમે ક્યારેય પણ કૉલ કાપીને અમારા SMS માંના નંબર પર પાછો કૉલ કરી શકો છો, અથવા કોઈ વ્યક્તિ સાથે વાત કરવાનું કહી શકો છો.",
                      "Tamari suraksha mate: ame kyarey bank OTP, PIN, password ke aakho card number nahi maangiye. "
                      "Ame fakt aa call daramiyan moklelo {business} call code j puchhishu. "
                      "Tame kyarey pan call kaapine amara SMS maana number par paachho call kari shako chho, athva koi vyakti saathe vaat karvanu kahi shako chho."),
    "privacy_notice": ("આ કૉલ રેકોર્ડ થઈ રહ્યો છે. હેતુ: {business} માટે તમારી KYC વિગતોની પુષ્ટિ કરવી. "
                       "અમે રેકોર્ડિંગ {retention} દિવસ રાખીએ છીએ અને પછી કાઢી નાખીએ છીએ. "
                       "ફરિયાદ માટે અમારા ફરિયાદ અધિકારીનો {grievance} પર સંપર્ક કરો. "
                       "તમે ક્યારેય પણ 'બંધ કરો' કહીને રોકી શકો છો. તમે 'ધીમે બોલો' અથવા 'પછી કૉલ કરો' પણ કહી શકો છો.",
                       "Aa call record thai rahyo chhe. Hetu: {business} mate tamari KYC vigatoni pushti karvi. "
                       "Ame recording {retention} divas raakhiye chhiye ane pachhi kaadhi naakhiye chhiye. "
                       "Fariyaad mate amara fariyaad adhikarino {grievance} par sampark karo. "
                       "Tame kyarey pan 'bandh karo' kahine roki shako chho. Tame 'dhime bolo' athva 'pachhi call karo' pan kahi shako chho."),
    "consent_ask": ("શું તમે આ રેકોર્ડ થતો કૉલ ચાલુ રાખવા સંમત છો? કૃપા કરીને હા કે ના કહો.",
                    "Shu tame aa record thato call chalu raakhva sammat chho? Krupa karine haa ke na kaho."),
    "helper_ask": ("જો કોઈ તમને મદદ કરી રહ્યું હોય, તો અમે તે તમારા રેકોર્ડમાં નોંધીએ છીએ. શું આ કૉલ પર પરિવારનું કોઈ તમને મદદ કરી રહ્યું છે?",
                   "Jo koi tamne madad kari rahyu hoy, to ame te tamara recordma nondhiye chhiye. Shu aa call par parivaarnu koi tamne madad kari rahyu chhe?"),
    "helper_noted": ("આભાર. મદદ કરનાર વ્યક્તિ કૉલ પર રહી શકે છે, પણ જવાબ {name} એ જ આપવા પડશે. "
                     "અમે {name} ના નોંધાયેલા ફોન પર એક કોડ પણ મોકલીશું.",
                     "Aabhaar. Madad karnaar vyakti call par rahi shake chhe, pan javaab {name} e j aapva padshe. "
                     "Ame {name} na nondhayela phone par ek code pan moklishu."),
    "progress_start": ("હવે થોડી નાની ચકાસણી, લગભગ બે મિનિટ લાગશે.", "Have thodi naani chakaasani, lagbhag be minit laagshe."),
    "last_one": ("છેલ્લો પ્રશ્ન.", "Chhello prashna."),
    "yesno_only": ("કૃપા કરીને ફક્ત હા કે ના કહો.", "Krupa karine fakt haa ke na kaho."),
    "refused": ("કોઈ વાંધો નહીં, અમે આગળ નહીં વધીએ. તમારા સમય બદલ આભાર. આવજો.",
                "Koi vaandho nahi, ame aagal nahi vadhiye. Tamara samay badal aabhaar. Aavjo."),
    "stopped": ("ઠીક છે, મેં કૉલ બંધ કર્યો છે. હવે કંઈ પૂછવામાં નહીં આવે. આભાર. આવજો.",
                "Theek chhe, mein call bandh karyo chhe. Have kai puchhvama nahi aave. Aabhaar. Aavjo."),
    "callback_ok": ("કોઈ વાંધો નહીં. અમે તમને પછી ફરી કૉલ કરીશું. આભાર. આવજો.",
                    "Koi vaandho nahi. Ame tamne pachhi fari call karishu. Aabhaar. Aavjo."),
    "slower_ok": ("ચોક્કસ, હું ધીમે બોલીશ.", "Chokkas, hu dhime bolish."),
    "thanks": ("આભાર.", "Aabhaar."),
    "astra_id_notice": ("જરૂર પડે તો, અમે તમારો 4 અંકનો Astra ID પણ પૂછી શકીએ. તે તમારી શાખાએ તમને રૂબરૂ, ચિઠ્ઠી કે પાસબુકના સિક્કા પર આપ્યો છે. અમે તે ક્યારેય SMS થી મોકલતા નથી, અને તે બેંક OTP નથી.", "Jaroor pade to, ame tamaro 4 ankno Astra ID pan poochhi shakiye. Te tamari shakhae tamne roobaroo, chiththi ke passbookna sikka par aapyo chhe. Ame te kyarey SMS thi mokalta nathi, ane te bank OTP nathi."),
    "astra_id_ask": ("કૃપા કરીને તમારો 4 અંકનો Astra ID કહો. તે તમારી શાખાની ચિઠ્ઠી કે પાસબુકના સિક્કા પર છે.", "Krupa karine tamaro 4 ankno Astra ID kaho. Te tamari shakhani chiththi ke passbookna sikka par chhe."),
    "astra_id_ask_extra": ("વધારાની સલામતી માટે, કૃપા કરીને તમારી શાખાની ચિઠ્ઠી પરનો 4 અંકનો Astra ID પણ કહો.", "Vadharani salamati mate, krupa karine tamari shakhani chiththi parno 4 ankno Astra ID pan kaho."),
    "astra_id_rephrase": ("કૃપા કરીને તમારા Astra ID ના 4 અંક એક પછી એક કહો.", "Krupa karine tamara Astra ID na 4 ank ek pachhi ek kaho."),
    "astra_id_wrong": ("આ Astra ID અમારા રેકોર્ડ સાથે મળતો નથી. કૃપા કરીને ચિઠ્ઠી જોઈને ફરી એક વાર કહો.", "Aa Astra ID amara record sathe malto nathi. Krupa karine chiththi joine fari ek vaar kaho."),
    "astra_id_ok": ("આભાર, તમારો Astra ID મેળ ખાય છે.", "Aabhar, tamaro Astra ID mel khaay chhe."),
    "astra_id_none": ("કોઈ વાંધો નહીં.", "Koi vandho nahi."),
    "dob_ask": ("તમારી ઓળખ ખાતરી કરવા, કૃપા કરીને તમારી જન્મતારીખ કહો. ઉદાહરણ તરીકે: 03 જૂન 2000.", "Tamari olakh khaatri karva, krupa karine tamari janmatarikh kaho. Udaaharan tarike: 03 June 2000."),
    "dob_rephrase": ("તમારી જન્મતારીખ આ રીતે કહો: 03 જૂન 2000.", "Tamari janmatarikh aa rite kaho: 03 June 2000."),
    "dob_options": ("ફક્ત આંકડા કહો: પહેલા દિવસ, પછી મહિનો, પછી વર્ષ.", "Fakt aankda kaho: pehla divas, pachhi mahino, pachhi varsh."),
    "heard": ("મેં સાંભળ્યું: {value}.", "Mein saambhalyu: {value}."),
    "match": ("આ અમારા રેકોર્ડ સાથે મેળ ખાય છે.", "Aa amara record saathe mel khaay chhe."),
    "no_match": ("આ અમારા રેકોર્ડ સાથે મેળ ખાતું નથી.", "Aa amara record saathe mel khaatu nathi."),
    "pan_ask": ("કૃપા કરીને તમારા PAN કાર્ડના છેલ્લા ચાર અંક કહો.", "Krupa karine tamara PAN cardna chhella chaar ank kaho."),
    "pan_rephrase": ("કૃપા કરીને PAN કાર્ડના ચાર અંક એક પછી એક કહો.", "Krupa karine PAN cardna chaar ank ek pachhi ek kaho."),
    "pan_options": ("ફક્ત ચાર અંક કહો, ઉદાહરણ તરીકે: 1, 2, 3, 4.", "Fakt chaar ank kaho, udaharan tarike: 1, 2, 3, 4."),
    "otp_ask": ("મેં હમણાં જ તમારા નોંધાયેલા મોબાઇલ નંબર પર {business} તરફથી 4 અંકનો કૉલ કોડ SMS થી મોકલ્યો છે. "
                "કૃપા કરીને મને એ 4 અંક વાંચી સંભળાવો.",
                "Mein hamna j tamara nondhayela mobile number par {business} taraf thi 4 ankno call code SMS thi moklyo chhe. "
                "Krupa karine mane e 4 ank vaanchi sambhlaavo."),
    "otp_rephrase": ("કૃપા કરીને {business} નો SMS ખોલો અને 4 અંક એક પછી એક વાંચો.",
                     "Krupa karine {business} no SMS kholo ane 4 ank ek pachhi ek vaancho."),
    "otp_ok": ("આભાર, કોડ મેળ ખાય છે.", "Aabhaar, code mel khaay chhe."),
    "otp_wrong": ("એ કોડ મેળ ખાતો નથી.", "E code mel khaato nathi."),
    "otp_unavailable": ("અત્યારે SMS કોડ મોકલી શકાયો નથી, તેથી અમારા કર્મચારી આ કૉલની ફરી ચકાસણી કરશે.",
                        "Atyare SMS code mokli shakaayo nathi, tethi amara karmachari aa callni fari chakaasni karshe."),
    "verify_failed": ("માફ કરશો, હું તમારી ઓળખ ખાતરી કરી શકી નથી. {business} ના કર્મચારી તમને પાછો કૉલ કરશે. આવજો.",
                      "Maaf karsho, hu tamari olakh khaatri kari shaki nathi. {business} na karmachari tamne paachho call karshe. Aavjo."),
    "confirm_name": ("અમારા રેકોર્ડમાં તમારું નામ {value} છે. શું આ સાચું છે?", "Amara recordma tamaru naam {value} chhe. Shu aa saachu chhe?"),
    "confirm_address": ("અમારા રેકોર્ડમાં તમારું સરનામું {value} છે. શું આ સાચું છે?",
                        "Amara recordma tamaru sarnamu {value} chhe. Shu aa saachu chhe?"),
    "ask_correct_name": ("ઠીક છે. કૃપા કરીને તમારું સાચું નામ કહો.", "Theek chhe. Krupa karine tamaru saachu naam kaho."),
    "ask_correct_address": ("ઠીક છે. કૃપા કરીને તમારું સાચું સરનામું કહો.", "Theek chhe. Krupa karine tamaru saachu sarnamu kaho."),
    "correction_repeat": ("મેં સાંભળ્યું: {value}. શું આ સાચું છે?", "Mein saambhalyu: {value}. Shu aa saachu chhe?"),
    "correction_saved": ("આભાર, અમારા કર્મચારી અપડેટ કરી શકે તે માટે મેં આ નોંધી લીધું છે.",
                         "Aabhaar, amara karmachari update kari shake te mate mein aa nondhi lidhu chhe."),
    "closing_ok": ("તમારી બધી વિગતોની પુષ્ટિ થઈ ગઈ છે. આભાર, {name}. તમારો દિવસ શુભ રહે. આવજો.",
                   "Tamari badhi vigatoni pushti thai gai chhe. Aabhaar, {name}. Tamaro divas shubh rahe. Aavjo."),
    "closing_corrections": ("આભાર, {name}. તમારી વિગતોની પુષ્ટિ થઈ ગઈ છે, અને અમારા કર્મચારી તમારો સુધારો તપાસશે. આવજો.",
                            "Aabhaar, {name}. Tamari vigatoni pushti thai gai chhe, ane amara karmachari tamaro sudharo tapaasshe. Aavjo."),
    "handoff": ("ચોક્કસ. હું {business} ના કર્મચારીને તમને કૉલ કરવાનું કહીશ. આભાર. આવજો.",
                "Chokkas. Hu {business} na karmachari ne tamne call karvanu kahish. Aabhaar. Aavjo."),
    "too_many": ("માફ કરશો, મને સમજવામાં મુશ્કેલી પડી રહી છે. અમારા કર્મચારી તમને પાછો કૉલ કરશે. આવજો.",
                 "Maaf karsho, mane samajvama mushkeli padi rahi chhe. Amara karmachari tamne paachho call karshe. Aavjo."),
    "sorry_hear": ("માફ કરશો, મને તમારો અવાજ સંભળાયો નહીં. ફરીથી કહેશો?", "Maaf karsho, mane tamaro avaaj sambhalaayo nahi. Farithi kahesho?"),
    "no_answer_end": ("હજુ પણ તમારો અવાજ સંભળાતો નથી. અમે પછી ફરી કૉલ કરીશું. આવજો.",
                      "Haju pan tamaro avaaj sambhalaato nathi. Ame pachhi fari call karishu. Aavjo."),
    "unclear": ("માફ કરશો, મને સમજાયું નહીં.", "Maaf karsho, mane samjaayu nahi."),
    "lang_offer": ("બીજી ભાષામાં વાત કરવી હોય, તો ફક્ત એ ભાષાનું નામ કહો.", "Biji bhashama vaat karvi hoy, to fakt e bhashanu naam kaho."),
    "lang_switched": ("ચોક્કસ, ચાલો ગુજરાતીમાં વાત કરીએ.", "Chokkas, chalo Gujaratima vaat kariye."),
    "resume_bridge": ("જ્યાં અટકી હતી ત્યાંથી આગળ:", "Jyaan ataki hati tyaanthi aagal:"),
    "continue_check": ("શું આપણે આગળ વધીએ?", "Shu aapne aagal vadhiye?"),
    "finish_notice_first": ("એક ક્ષણ, પહેલા મને સૂચના પૂરી કરવા દો.", "Ek kshan, pehla mane suchna puri karva do."),
    "side_future_call": ("હા, તમે ઇચ્છો તો અમે ફરી કૉલ કરી શકીએ. તમે ક્યારેય પણ 'પછી કૉલ કરો' કહી શકો છો.",
                         "Haa, tame ichchho to ame fari call kari shakiye. Tame kyarey pan 'pachhi call karo' kahi shako chho."),
    "side_purpose": ("આ કૉલ ફક્ત {business} માટે તમારી KYC વિગતોની પુષ્ટિ કરવા માટે છે. "
                     "અમે ક્યારેય તમારો બેંક OTP, PIN કે પાસવર્ડ નહીં માંગીએ.",
                     "Aa call fakt {business} mate tamari KYC vigatoni pushti karva mate chhe. "
                     "Ame kyarey tamaro bank OTP, PIN ke password nahi maangiye."),
    "side_identity": ("હું Astra છું, {business} ની સ્વચાલિત વૉઇસ આસિસ્ટન્ટ. તમે ક્યારેય પણ કોઈ વ્યક્તિ સાથે વાત કરવાનું કહી શકો છો.",
                      "Hu Astra chhu, {business} ni swachalit voice assistant. Tame kyarey pan koi vyakti saathe vaat karvanu kahi shako chho."),
    "side_how_long": ("આમાં લગભગ બે મિનિટ લાગે છે.", "Aama lagbhag be minute laage chhe."),
    "side_wait": ("ચોક્કસ, આરામથી. તૈયાર હો ત્યારે 'આગળ વધો' કહો.", "Chokkas, aaraamthi. Taiyaar ho tyare 'aagal vadho' kaho."),
    "side_other": ("આ કૉલ પર હું ફક્ત તમારી KYC વિગતોની પુષ્ટિમાં મદદ કરી શકું છું. "
                   "બીજી કોઈ બાબત માટે તમે કોઈ વ્યક્તિ સાથે વાત કરવાનું કહી શકો છો.",
                   "Aa call par hu fakt tamari KYC vigatoni pushtima madad kari shaku chhu. "
                   "Biji koi baabat mate tame koi vyakti saathe vaat karvanu kahi shako chho."),
    "resume_declined": ("કોઈ વાંધો નહીં. તેના બદલે અમે તમને પછી કૉલ કરીએ?", "Koi vaandho nahi. Tena badle ame tamne pachhi call kariye?"),
    "emp_angry": ("તકલીફ માટે ખરેખર માફ કરશો. હું આ જલ્દી પૂરું કરીશ.", "Takleef mate kharekhar maaf karsho. Hu aa jaldi puru karish."),
    "emp_worried": ("હું સંપૂર્ણ સમજું છું. આવા કૉલ પર સાવધ રહેવું સારું જ છે.", "Hu sampoorna samju chhu. Aava call par saavdhan rahevu saaru j chhe."),
    "emp_confused": ("કોઈ વાંધો નહીં, હું સરળ રીતે કહું છું.", "Koi vaandho nahi, hu saral rite kahu chhu."),
    "emp_busy": ("ચોક્કસ, હું ટૂંકમાં પતાવીશ.", "Chokkas, hu tunkma pataavish."),
    "emp_sad": ("આ સાંભળીને ખૂબ દુઃખ થયું. આપણે આ બીજા સમયે કરી શકીએ. શું હું તમને પછી કૉલ કરું?",
                "Aa saambhaline khub dukh thayu. Aapne aa bija samaye kari shakiye. Shu hu tamne pachhi call karu?"),
    "still_there": ("શું તમે લાઇન પર છો? આરામથી કહો, હું સાંભળી રહી છું.", "Shu tame line par chho? Aaraamthi kaho, hu saambhali rahi chhu."),
    "options_offer": ("હું તમને બરાબર મદદ કરવા માંગું છું. "
                      "આપણે KYC ચાલુ રાખી શકીએ, હું કર્મચારીને તમને કૉલ કરવાનું કહી શકું, અથવા હું પછી ફરી કૉલ કરી શકું. "
                      "તમને શું ગમશે?",
                      "Hu tamne barabar madad karva maangu chhu. "
                      "Aapne KYC chalu raakhi shakiye, hu karmachari ne tamne call karvanu kahi shaku, athva hu pachhi fari call kari shaku. "
                      "Tamne shu gamshe?"),
    "continue_check_2": ("હવે આપણે તમારા KYC પર પાછા જઈએ?", "Have aapne tamara KYC par paachha jaiye?"),
    "continue_check_3": ("જ્યાં અટક્યા હતા ત્યાંથી આગળ વધીએ?", "Jyaan atakya hata tyaanthi aagal vadhiye?"),
    "take_your_time": ("કોઈ વાંધો નહીં, આરામથી. તૈયાર હો ત્યારે ફક્ત 'આગળ વધો' કહો.",
                       "Koi vaandho nahi, aaraamthi. Taiyaar ho tyare fakt 'aagal vadho' kaho."),
    "kb_which_details": ("બસ થોડી નાની બાબતો: તમારી જન્મતારીખ, SMS થી મોકલેલો 4 અંકનો કોડ, અને તમારા નામ અને સરનામાની ચકાસણી. "
                         "બીજું કંઈ નહીં, અને ક્યારેય તમારી બેંક વિગતો નહીં.",
                         "Bas thodi naani baabto: tamari janmatarikh, SMS thi moklelo 4 ankno code, ane tamara naam ane sarnamani chakaasni. "
                         "Biju kai nahi, ane kyarey tamari bank vigato nahi."),
    "kb_why_kyc": ("KYC નિયમો મુજબ નાણાકીય કંપનીઓએ ગ્રાહકની વિગતો અદ્યતન રાખવી પડે છે. "
                   "તેનાથી તમારું ખાતું ચાલુ રહે છે અને દુરુપયોગથી સુરક્ષિત રહે છે.",
                   "KYC niyamo mujab naanakiya kampanioe grahakni vigato adyatan raakhvi pade chhe. "
                   "Tenaathi tamaru khaatu chalu rahe chhe ane durupyogthi surakshit rahe chhe."),
    "kb_if_not_done": ("વિગતોની પુષ્ટિ ન થાય તો, અપડેટ થાય ત્યાં સુધી તમારું ખાતું રોકાઈ શકે છે. અત્યારે આમાં ફક્ત બે મિનિટ લાગે છે.",
                       "Vigatoni pushti na thaay to, update thaay tyaan sudhi tamaru khaatu rokaai shake chhe. Atyare aama fakt be minute laage chhe."),
    "kb_cost": ("આનો કોઈ ચાર્જ નથી. આ કૉલ પર અમે ક્યારેય તમને પૈસા ભરવાનું નહીં કહીએ.",
                "Aano koi charge nathi. Aa call par ame kyarey tamne paisa bharvanu nahi kahiye."),
    "kb_number_source": ("આ તમારા {business} ખાતામાં નોંધાયેલો મોબાઇલ નંબર છે.", "Aa tamara {business} khaatama nondhayelo mobile number chhe."),
    "kb_branch": ("હા, તમે ઓળખપત્ર સાથે શાખામાં પણ જઈ શકો છો. આ કૉલ ફક્ત તમારો ધક્કો બચાવે છે.",
                  "Haa, tame olakhpatra saathe shaakhama pan jai shako chho. Aa call fakt tamaro dhakko bachaave chhe."),
    "kb_data_safety": ("તમારી વિગતો ફક્ત {business} પાસે જ રહે છે, એન્ક્રિપ્ટ કરીને રાખવામાં આવે છે, અને નિયત સમય પછી રેકોર્ડિંગ કાઢી નાખવામાં આવે છે.",
                       "Tamari vigato fakt {business} paase j rahe chhe, encrypt karine raakhvama aave chhe, ane niyat samay pachhi recording kaadhi naakhvama aave chhe."),
    "kb_sms_code": ("કોડ એટલે આ કૉલ દરમિયાન {business} તરફથી આવેલા SMS માંનો 4 અંકનો નંબર. "
                    "તે ફક્ત સાબિત કરે છે કે આ ફોન તમારો છે. જો હજુ ન આવ્યો હોય, તો કૃપા કરીને થોડી સેકન્ડ રાહ જુઓ.",
                    "Code etle aa call daramiyan {business} taraf thi aavela SMS maano 4 ankno number. "
                    "Te fakt saabit kare chhe ke aa phone tamaro chhe. Jo haju na aavyo hoy, to krupa karine thodi second raah juo."),
    "kb_how_are_you": ("હું મજામાં છું, પૂછવા બદલ આભાર!", "Hu majama chhu, puchhva badal aabhaar!"),
    "kb_thanks": ("તમારું સ્વાગત છે, આનંદ થયો!", "Tamaru swaagat chhe, aanand thayo!"),
    "kb_time": ("અત્યારે સમય {value} છે.", "Atyare samay {value} chhe."),
    "kb_unknown": ("સારો પ્રશ્ન છે, પણ આ કૉલ પર હું તે જોઈ શકતી નથી. આજે હું ફક્ત તમારા KYC માં મદદ કરવા માટે છું.",
                   "Saaro prashna chhe, pan aa call par hu te joi shakti nathi. Aaje hu fakt tamara KYC ma madad karva mate chhu."),
}

NUMBERS = number_table("""
0 શૂન્ય
1 એક
2 બે
3 ત્રણ
4 ચાર
5 પાંચ
6 છ
7 સાત
8 આઠ
9 નવ
10 દસ
11 અગિયાર agiyaar
12 બાર
13 તેર
14 ચૌદ
15 પંદર pandar
16 સોળ
17 સત્તર
18 અઢાર adhaar
19 ઓગણીસ ognis
20 વીસ
21 એકવીસ
22 બાવીસ
23 તેવીસ
24 ચોવીસ
25 પચ્ચીસ
26 છવ્વીસ
27 સત્તાવીસ
28 અઠ્ઠાવીસ
29 ઓગણત્રીસ
30 ત્રીસ
31 એકત્રીસ
32 બત્રીસ
33 તેત્રીસ
34 ચોત્રીસ
35 પાંત્રીસ
36 છત્રીસ
37 સાડત્રીસ
38 આડત્રીસ
39 ઓગણચાલીસ
40 ચાલીસ
41 એકતાલીસ
42 બેતાલીસ
43 તેતાલીસ
44 ચુંમાલીસ
45 પિસ્તાલીસ
46 છેતાલીસ
47 સુડતાલીસ
48 અડતાલીસ
49 ઓગણપચાસ
50 પચાસ
51 એકાવન
52 બાવન
53 ત્રેપન
54 ચોપન
55 પંચાવન
56 છપ્પન
57 સત્તાવન
58 અઠ્ઠાવન
59 ઓગણસાઠ
60 સાઠ
61 એકસઠ
62 બાસઠ
63 ત્રેસઠ
64 ચોસઠ
65 પાંસઠ
66 છાસઠ
67 સડસઠ
68 અડસઠ
69 ઓગણસિત્તેર
70 સિત્તેર sitter
71 એકોતેર ekoter
72 બોતેર boter
73 તોતેર toter
74 ચુમોતેર chumoter
75 પંચોતેર panchoter
76 છોતેર chhoter
77 સિત્યોતેર sityoter
78 ઇઠ્યોતેર ithyoter
79 ઓગણએંસી ognaensi
80 એંસી ensi
81 એક્યાસી ekyasi
82 બ્યાસી byasi
83 ત્યાસી tyasi
84 ચોર્યાસી choryasi
85 પંચ્યાસી panchyasi
86 છ્યાસી chhyasi
87 સિત્યાસી sityasi
88 ઇઠ્યાસી ithyasi
89 નેવ્યાસી nevyasi
90 નેવું nevu
91 એકાણું ekanu
92 બાણું banu
93 ત્રાણું tranu
94 ચોરાણું choranu
95 પંચાણું panchanu
96 છન્નું chhannu
97 સત્તાણું sattanu
98 અઠ્ઠાણું aththanu
99 નવ્વાણું navvanu
""")
NUMBERS.update({"ઈઠ્યાસી": 88, "ઈઠ્યોતેર": 78, "છ્યોતેર": 76})
# Years: "ઓગણીસો ઇઠ્યોતેર" (19-hundred 78).
HUNDREDS = {"એકસો": 100, "બસો": 200, "ત્રણસો": 300, "ચારસો": 400, "પાંચસો": 500, "છસો": 600, "સાતસો": 700,
            "આઠસો": 800, "નવસો": 900, "ઓગણીસો": 1900, "ognisso": 1900}
SCALE_100 = {"સો"}
SCALE_1000 = {"હજાર"}

WORDS = {
    "yes": {"હા", "હાં", "બરાબર", "ઠીક", "ચોક્કસ", "સાચું", "barabar", "chokkas", "saachu"},
    "no": {"ના", "નહીં", "નહિ", "નથી", "ખોટું", "nathi", "khotu"},
    "stop": {"બંધ", "રોકો", "મૂકો", "મૂકું", "bandh"},
    "stop_ok": {"કરો", "હવે"},
    "human": {"માણસ", "વ્યક્તિ", "કર્મચારી", "અધિકારી", "maanas"},
    "human_prefix": ("માણસ", "કર્મચાર"),
    "repeat": {"શું", "ફરીથી", "farithi"},
    "lang_name": {"gujarati", "ગુજરાતી", "ગુજરાતીમાં", "गुजराती", "ಗುಜರಾತಿ", "குஜராத்தி", "గుజరాతీ"},
    "lang_prefix": "ગુજરાતી",
    "hints": {"chhe", "chhu", "nathi", "maru", "maaru", "tame", "tamaru", "saru", "barabar", "kem"},
    "later": {"પછી", "કાલે", "સાંજે", "pachhi", "kaale"},
    "busy_word": {"વ્યસ્ત", "vyast"},
    "call_words": {"કરો"},
    "helper": {"દીકરો", "દીકરી", "પત્ની", "પતિ", "ભાઈ", "બહેન", "પિતા", "મમ્મી", "dikro", "dikri"},
    "backchannel": {"હં", "હા", "હમ્મ", "ઠીક", "બરાબર"},
    "continue": {"આગળ", "ચાલો", "વધો", "ચાલુ", "aagal", "vadho"},
    "q_any": {"શું", "કેમ", "ક્યારે", "કોણ", "કેવી", "ક્યાં", "કેટલો", "કેટલું", "કેટલા", "kyare", "ketlu"},
    "q_verbs": {"કરશો", "આવશો", "karsho", "aavsho"},
    "bot": {"રોબોટ", "મશીન"},
    "who": {"કોણ"},
    "purpose": {"કેમ", "શા"},
    "safety": {"છેતરપિંડી", "chhetarpindi"},
    "again": {"કાલે", "ફરી", "પછી", "fari", "pachhi"},
    "come": {"આવશો", "aavsho"},
    "time": {"સમય", "મિનિટ"},
    "how_much": {"કેટલો", "કેટલું", "કેટલા", "ketlo", "ketlu"},
    "wait": {"થોભો", "રાહ", "thobho"},
    "slow": {"ધીમે", "ધીમેથી", "ધીરે", "ધીમું", "dhime", "dhimethi"},
    "you": {"તમે", "આપ", "tame"},
    "lead_fillers": {"મારું", "મારો", "નામ", "સરનામું", "maru"},
    "trail_fillers": {"છે", "chhe"},
    "loans": {"કૉલ": "call", "કોલ": "call", "ડિટેલ્સ": "details", "ઓકે": "ok", "યસ": "yes", "મેસેજ": "message",
              "કોડ": "code", "ફ્રોડ": "fraud", "ટાઇમ": "time", "બેંક": "bank", "બિઝી": "busy", "વેઇટ": "wait",
              "સોરી": "sorry", "પ્લીઝ": "please", "કટ": "cut", "થેંક્સ": "thanks", "ફોન": "phone", "નંબર": "number",
              "ડેટા": "data", "બ્રાન્ચ": "branch", "કન્ટિન્યુ": "continue", "કેવાયસી": "kyc", "હેલો": "hello"},
    "angry": {"કંટાળો", "ગુસ્સો", "હેરાન", "ત્રાસ", "gusso", "heraan"},
    "worried": {"ડર", "છેતરપિંડી"},
    "confused": {"સમજાયું", "સમજાતું", "સમજ્યો", "samjayu"},
    "confused_always": {"ગૂંચવણ"},
    "busy": {"ઉતાવળ", "જલ્દી", "ગાડી", "ડ્રાઇવિંગ", "વ્યસ્ત", "utaval"},
    "sad": {"હોસ્પિટલ", "હોસ્પિટલમાં", "બીમાર", "ગુજરી", "અકસ્માત", "ઓપરેશન", "bimaar"},
    "details": {"વિગતો", "વિગત", "માહિતી", "vigat", "mahiti"},
    "need": {"જોઈએ", "જોઈશે", "શું", "joie"},
    "kyc_why": {"કેમ", "જરૂરી", "ફરજિયાત", "jaruri"},
    "happen": {"થશે", "thashe"},
    "money": {"પૈસા", "ચાર્જ", "ફી", "ખર્ચ", "paisa"},
    "fee": {"ચાર્જ", "ફી"},
    "number": set(),
    "from_where": {"ક્યાંથી", "મળ્યો", "કેવી", "kyanthi", "malyo"},
    "branch": {"શાખા", "શાખામાં", "ઓફિસ"},
    "data": set(),
    "sms": set(),
    "not_come": {"આવ્યો", "આવ્યું", "મળ્યો", "aavyo"},
    "thanks": {"આભાર", "aabhaar", "aabhar"},
    "if": {"જો"},
}
# Romanised Gujarati number words that are English words ("be") or mean other things elsewhere.
SCOPED = {
    "numbers": {"be": 2, "tran": 3, "chha": 6, "nav": 9, "agiyar": 11, "baar": 12, "ter": 13, "chaud": 14, "sol": 16,
                "vis": 20, "trees": 30},
    "q_any": {"kem", "shu"},
}
HOW_ARE_YOU = [("કેમ", "છો"), ("kem", "chho")]
