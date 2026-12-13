"""Malayalam (മലയാളം)."""

CODE, NAME, NATIVE_NAME, SCRIPT = "ml", "Malayalam", "മലയാളം", "Malayalam"
LOCALE = SARVAM_CODE = "ml-IN"
REVIEW = "draft, pending native-speaker review (new)"

MONTHS = ["ജനുവരി", "ഫെബ്രുവരി", "മാർച്ച്", "ഏപ്രിൽ", "മേയ്", "ജൂൺ", "ജൂലൈ",
          "ഓഗസ്റ്റ്", "സെപ്റ്റംബർ", "ഒക്ടോബർ", "നവംബർ", "ഡിസംബർ"]

LINES = {
    "greeting": ("നമസ്കാരം {name}, ഞാൻ {business}-ൽ നിന്ന് Astra ആണ് സംസാരിക്കുന്നത്.",
                 "Namaskaaram {name}, njaan {business}-il ninnu Astra aanu samsaarikkunnathu."),
    "safety_notice": ("നിങ്ങളുടെ സുരക്ഷയ്ക്കായി: ഞങ്ങൾ ഒരിക്കലും ബാങ്ക് OTP, PIN, പാസ്‌വേഡ് അല്ലെങ്കിൽ മുഴുവൻ കാർഡ് നമ്പർ ചോദിക്കില്ല. "
                      "ഈ കോളിനിടെ ഞങ്ങൾ അയയ്ക്കുന്ന {business} കോൾ കോഡ് മാത്രമേ ചോദിക്കൂ. "
                      "നിങ്ങൾക്ക് എപ്പോൾ വേണമെങ്കിലും കോൾ കട്ട് ചെയ്ത് ഞങ്ങളുടെ SMS-ലെ നമ്പറിലേക്ക് തിരികെ വിളിക്കാം, അല്ലെങ്കിൽ ഒരു വ്യക്തിയോട് സംസാരിക്കാൻ ആവശ്യപ്പെടാം.",
                      "Ningalude surakshaykkaayi: njangal orikkalum bank OTP, PIN, password allenkil muzhuvan card number chodikkilla. "
                      "Ee callinide njangal ayaykkunna {business} call code maathrame chodikkoo. "
                      "Ningalkku eppol venamenkilum call cut cheythu njangalude SMS-le numberilekku thirike vilikkaam, allenkil oru vyakthiyodu samsaarikkaan aavashyappedaam."),
    "privacy_notice": ("ഈ കോൾ റെക്കോർഡ് ചെയ്യുന്നുണ്ട്. ഉദ്ദേശ്യം: {business}-നായി നിങ്ങളുടെ KYC വിവരങ്ങൾ സ്ഥിരീകരിക്കുക. "
                       "ഞങ്ങൾ റെക്കോർഡിംഗ് {retention} ദിവസം സൂക്ഷിക്കും, പിന്നീട് ഇല്ലാതാക്കും. "
                       "പരാതികൾക്ക് ഞങ്ങളുടെ പരാതി ഓഫീസറെ {grievance}-ൽ ബന്ധപ്പെടുക. "
                       "'നിർത്തൂ' എന്ന് പറഞ്ഞ് നിങ്ങൾക്ക് എപ്പോൾ വേണമെങ്കിലും നിർത്താം. 'പതുക്കെ പറയൂ' അല്ലെങ്കിൽ 'പിന്നെ വിളിക്കൂ' എന്നും പറയാം.",
                       "Ee call record cheyyunnundu. Uddeshyam: {business}-naayi ningalude KYC vivarangal sthireekarikkuka. "
                       "Njangal recording {retention} divasam sookshikkum, pinneedu illaathaakkum. "
                       "Paraathikalkku njangalude paraathi officere {grievance}-il bandhappeduka. "
                       "'Nirthoo' ennu paranju ningalkku eppol venamenkilum nirthaam. 'Pathukke parayoo' allenkil 'pinne vilikkoo' ennum parayaam."),
    "consent_ask": ("റെക്കോർഡ് ചെയ്യുന്ന ഈ കോൾ തുടരാൻ നിങ്ങൾ സമ്മതിക്കുന്നുണ്ടോ? ദയവായി അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് പറയൂ.",
                    "Record cheyyunna ee call thudaraan ningal sammathikkunnundo? Dayavaayi athe allenkil illa ennu parayoo."),
    "helper_ask": ("ആരെങ്കിലും നിങ്ങളെ സഹായിക്കുന്നുണ്ടെങ്കിൽ, ഞങ്ങൾ അത് നിങ്ങളുടെ രേഖയിൽ കുറിക്കും. ഈ കോളിൽ കുടുംബത്തിലെ ആരെങ്കിലും നിങ്ങളെ സഹായിക്കുന്നുണ്ടോ?",
                   "Aarenkilum ningale sahaayikkunnundenkil, njangal athu ningalude rekhayil kurikkum. Ee callil kudumbathile aarenkilum ningale sahaayikkunnundo?"),
    "helper_noted": ("നന്ദി. സഹായിക്കുന്നയാൾക്ക് കോളിൽ തുടരാം, പക്ഷേ ഉത്തരങ്ങൾ {name} തന്നെ നൽകണം. "
                     "{name}-ന്റെ രജിസ്റ്റർ ചെയ്ത ഫോണിലേക്ക് ഞങ്ങൾ ഒരു കോഡും അയയ്ക്കും.",
                     "Nandi. Sahaayikkunnayaalkku callil thudaraam, pakshe utharangal {name} thanne nalkanam. "
                     "{name}-nte register cheytha phonilekku njangal oru codum ayaykkum."),
    "progress_start": ("ഇനി കുറച്ച് ചെറിയ പരിശോധനകൾ, ഏകദേശം രണ്ട് മിനിറ്റ് എടുക്കും.", "Ini kurachu cheriya parishodhanakal, ekadesham randu minute edukkum."),
    "last_one": ("അവസാന ചോദ്യം.", "Avasaana chodyam."),
    "yesno_only": ("ദയവായി അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് മാത്രം പറയൂ.", "Dayavaayi athe allenkil illa ennu maathram parayoo."),
    "refused": ("കുഴപ്പമില്ല, ഞങ്ങൾ തുടരുന്നില്ല. നിങ്ങളുടെ സമയത്തിന് നന്ദി. നമസ്കാരം.",
                "Kuzhappamilla, njangal thudarunnilla. Ningalude samayathinu nandi. Namaskaaram."),
    "stopped": ("ശരി, ഞാൻ കോൾ നിർത്തി. ഇനി ഒന്നും ചോദിക്കില്ല. നന്ദി. നമസ്കാരം.",
                "Shari, njaan call nirthi. Ini onnum chodikkilla. Nandi. Namaskaaram."),
    "callback_ok": ("കുഴപ്പമില്ല. ഞങ്ങൾ പിന്നീട് നിങ്ങളെ തിരികെ വിളിക്കാം. നന്ദി. നമസ്കാരം.",
                    "Kuzhappamilla. Njangal pinneedu ningale thirike vilikkaam. Nandi. Namaskaaram."),
    "slower_ok": ("തീർച്ചയായും, ഞാൻ പതുക്കെ സംസാരിക്കാം.", "Theerchayaayum, njaan pathukke samsaarikkaam."),
    "thanks": ("നന്ദി.", "Nandi."),
    "astra_id_notice": ("ആവശ്യമെങ്കിൽ, നിങ്ങളുടെ 4 അക്ക Astra ID-യും ഞങ്ങൾ ചോദിച്ചേക്കാം. നിങ്ങളുടെ ശാഖ അത് നേരിട്ട്, സ്ലിപ്പിലോ പാസ്ബുക്ക് മുദ്രയിലോ നൽകിയിട്ടുണ്ട്. ഞങ്ങൾ അത് ഒരിക്കലും SMS വഴി അയയ്ക്കില്ല, അത് ബാങ്ക് OTP അല്ല.", "Aavashyamenkil, ningalude 4 akka Astra ID-yum njangal chodichchekkaam. Ningalude shaakha athu nerittu, slippilo passbook mudrayilo nalkiyittundu. Njangal athu orikkalum SMS vazhi ayaykkilla, athu bank OTP alla."),
    "astra_id_ask": ("ദയവായി നിങ്ങളുടെ 4 അക്ക Astra ID പറയൂ. അത് നിങ്ങളുടെ ശാഖയുടെ സ്ലിപ്പിലോ പാസ്ബുക്ക് മുദ്രയിലോ ഉണ്ട്.", "Dayavaayi ningalude 4 akka Astra ID parayoo. Athu ningalude shaakhayude slippilo passbook mudrayilo undu."),
    "astra_id_ask_extra": ("കൂടുതൽ സുരക്ഷയ്ക്കായി, നിങ്ങളുടെ ശാഖയുടെ സ്ലിപ്പിലെ 4 അക്ക Astra ID-യും പറയൂ.", "Kooduthal surakshaykkaayi, ningalude shaakhayude slippile 4 akka Astra ID-yum parayoo."),
    "astra_id_rephrase": ("നിങ്ങളുടെ Astra ID-യിലെ 4 അക്കങ്ങൾ ഓരോന്നായി പറയൂ.", "Ningalude Astra ID-yile 4 akkangal oronnaayi parayoo."),
    "astra_id_wrong": ("ആ Astra ID ഞങ്ങളുടെ രേഖകളുമായി യോജിക്കുന്നില്ല. സ്ലിപ്പ് നോക്കി ഒരിക്കൽ കൂടി പറയൂ.", "Aa Astra ID njangalude rekhakalumaayi yojikkunnilla. Slip nokki orikkal koodi parayoo."),
    "astra_id_ok": ("നന്ദി, നിങ്ങളുടെ Astra ID യോജിക്കുന്നു.", "Nandi, ningalude Astra ID yojikkunnu."),
    "astra_id_none": ("കുഴപ്പമില്ല.", "Kuzhappamilla."),
    "dob_ask": ("നിങ്ങളാണെന്ന് ഉറപ്പാക്കാൻ, ദയവായി നിങ്ങളുടെ ജനനത്തീയതി പറയൂ. ഉദാഹരണത്തിന്: 03 ജൂൺ 2000.",
                "Ningalaanennu urappaakkaan, dayavaayi ningalude jananatheeyathi parayoo. Udaaharanathinu: 03 June 2000."),
    "dob_rephrase": ("ജനനത്തീയതി ഇങ്ങനെ പറയൂ: 03 ജൂൺ 2000.", "Jananatheeyathi ingane parayoo: 03 June 2000."),
    "dob_options": ("അക്കങ്ങൾ മാത്രം പറയൂ: ആദ്യം ദിവസം, പിന്നെ മാസം, പിന്നെ വർഷം.",
                    "Akkangal maathram parayoo: aadyam divasam, pinne maasam, pinne varsham."),
    "heard": ("ഞാൻ കേട്ടത്: {value}.", "Njaan kettathu: {value}."),
    "match": ("ഇത് ഞങ്ങളുടെ രേഖകളുമായി ഒത്തുപോകുന്നു.", "Ithu njangalude rekhakalumaayi othupokunnu."),
    "no_match": ("ഇത് ഞങ്ങളുടെ രേഖകളുമായി ഒത്തുപോകുന്നില്ല.", "Ithu njangalude rekhakalumaayi othupokunnilla."),
    "pan_ask": ("ദയവായി നിങ്ങളുടെ PAN കാർഡിന്റെ അവസാനത്തെ നാല് അക്കങ്ങൾ പറയൂ.",
                "Dayavaayi ningalude PAN cardinte avasaanathe naalu akkangal parayoo."),
    "pan_rephrase": ("ദയവായി PAN കാർഡിന്റെ നാല് അക്കങ്ങൾ ഓരോന്നായി പറയൂ.", "Dayavaayi PAN cardinte naalu akkangal oronnaayi parayoo."),
    "pan_options": ("നാല് അക്കങ്ങൾ മാത്രം പറയൂ, ഉദാഹരണത്തിന്: 1, 2, 3, 4.", "Naalu akkangal maathram parayoo, udaaharanathinu: 1, 2, 3, 4."),
    "otp_ask": ("നിങ്ങളുടെ രജിസ്റ്റർ ചെയ്ത മൊബൈൽ നമ്പറിലേക്ക് {business}-ൽ നിന്ന് 4 അക്ക കോൾ കോഡുള്ള ഒരു SMS ഞാൻ ഇപ്പോൾ അയച്ചു. "
                "ദയവായി ആ 4 അക്കങ്ങൾ എനിക്ക് വായിച്ചു തരൂ.",
                "Ningalude register cheytha mobile numberilekku {business}-il ninnu 4 akka call codulla oru SMS njaan ippol ayachu. "
                "Dayavaayi aa 4 akkangal enikku vaayichu tharoo."),
    "otp_rephrase": ("ദയവായി {business}-ന്റെ SMS തുറന്ന് 4 അക്കങ്ങൾ ഓരോന്നായി വായിക്കൂ.",
                     "Dayavaayi {business}-nte SMS thurannu 4 akkangal oronnaayi vaayikkoo."),
    "otp_ok": ("നന്ദി, കോഡ് ശരിയാണ്.", "Nandi, code shariyaanu."),
    "otp_wrong": ("ആ കോഡ് ശരിയല്ല.", "Aa code shariyalla."),
    "otp_unavailable": ("ഇപ്പോൾ SMS കോഡ് അയയ്ക്കാൻ കഴിഞ്ഞില്ല, അതിനാൽ ഒരു ജീവനക്കാരൻ ഈ കോൾ വീണ്ടും പരിശോധിക്കും.",
                        "Ippol SMS code ayaykkaan kazhinjilla, athinaal oru jeevanakkaaran ee call veendum parishodhikkum."),
    "verify_failed": ("ക്ഷമിക്കണം, നിങ്ങളുടെ തിരിച്ചറിയൽ ഉറപ്പാക്കാൻ എനിക്ക് കഴിഞ്ഞില്ല. {business}-ലെ ഒരു ജീവനക്കാരൻ നിങ്ങളെ തിരികെ വിളിക്കും. നമസ്കാരം.",
                      "Kshamikkanam, ningalude thiricharival urappaakkaan enikku kazhinjilla. {business}-le oru jeevanakkaaran ningale thirike vilikkum. Namaskaaram."),
    "confirm_name": ("ഞങ്ങളുടെ രേഖയിൽ നിങ്ങളുടെ പേര് {value} എന്നാണ്. ഇത് ശരിയാണോ?",
                     "Njangalude rekhayil ningalude peru {value} ennaanu. Ithu shariyaano?"),
    "confirm_address": ("ഞങ്ങളുടെ രേഖയിൽ നിങ്ങളുടെ വിലാസം {value} എന്നാണ്. ഇത് ശരിയാണോ?",
                        "Njangalude rekhayil ningalude vilaasam {value} ennaanu. Ithu shariyaano?"),
    "ask_correct_name": ("ശരി. ദയവായി നിങ്ങളുടെ ശരിയായ പേര് പറയൂ.", "Shari. Dayavaayi ningalude shariyaaya peru parayoo."),
    "ask_correct_address": ("ശരി. ദയവായി നിങ്ങളുടെ ശരിയായ വിലാസം പറയൂ.", "Shari. Dayavaayi ningalude shariyaaya vilaasam parayoo."),
    "correction_repeat": ("ഞാൻ കേട്ടത്: {value}. ഇത് ശരിയാണോ?", "Njaan kettathu: {value}. Ithu shariyaano?"),
    "correction_saved": ("നന്ദി, ഞങ്ങളുടെ ജീവനക്കാർക്ക് അപ്ഡേറ്റ് ചെയ്യാനായി ഞാൻ ഇത് രേഖപ്പെടുത്തി.",
                         "Nandi, njangalude jeevanakkaarkku update cheyyaanaayi njaan ithu rekhappeduthi."),
    "closing_ok": ("നിങ്ങളുടെ എല്ലാ വിവരങ്ങളും സ്ഥിരീകരിച്ചു. നന്ദി, {name}. നല്ലൊരു ദിവസം ആശംസിക്കുന്നു. നമസ്കാരം.",
                   "Ningalude ellaa vivarangalum sthireekarichu. Nandi, {name}. Nalloru divasam aashamsikkunnu. Namaskaaram."),
    "closing_corrections": ("നന്ദി, {name}. നിങ്ങളുടെ വിവരങ്ങൾ സ്ഥിരീകരിച്ചു, നിങ്ങളുടെ തിരുത്തൽ ഞങ്ങളുടെ ജീവനക്കാർ പരിശോധിക്കും. നമസ്കാരം.",
                            "Nandi, {name}. Ningalude vivarangal sthireekarichu, ningalude thiruthal njangalude jeevanakkaar parishodhikkum. Namaskaaram."),
    "handoff": ("തീർച്ചയായും. {business}-ലെ ഒരു ജീവനക്കാരനോട് നിങ്ങളെ വിളിക്കാൻ ഞാൻ പറയാം. നന്ദി. നമസ്കാരം.",
                "Theerchayaayum. {business}-le oru jeevanakkaaranodu ningale vilikkaan njaan parayaam. Nandi. Namaskaaram."),
    "too_many": ("ക്ഷമിക്കണം, എനിക്ക് മനസ്സിലാക്കാൻ ബുദ്ധിമുട്ടുണ്ട്. ഒരു ജീവനക്കാരൻ നിങ്ങളെ തിരികെ വിളിക്കും. നമസ്കാരം.",
                 "Kshamikkanam, enikku manassilaakkaan buddhimuttundu. Oru jeevanakkaaran ningale thirike vilikkum. Namaskaaram."),
    "sorry_hear": ("ക്ഷമിക്കണം, നിങ്ങൾ പറഞ്ഞത് കേട്ടില്ല. ഒന്നുകൂടി പറയാമോ?", "Kshamikkanam, ningal paranjathu kettilla. Onnukoodi parayaamo?"),
    "no_answer_end": ("ഇപ്പോഴും നിങ്ങളെ കേൾക്കാൻ കഴിയുന്നില്ല. ഞങ്ങൾ പിന്നീട് വീണ്ടും വിളിക്കാം. നമസ്കാരം.",
                      "Ippozhum ningale kelkkaan kazhiyunnilla. Njangal pinneedu veendum vilikkaam. Namaskaaram."),
    "unclear": ("ക്ഷമിക്കണം, എനിക്ക് മനസ്സിലായില്ല.", "Kshamikkanam, enikku manassilaayilla."),
    "lang_offer": ("മറ്റൊരു ഭാഷയിൽ സംസാരിക്കണമെങ്കിൽ, ആ ഭാഷയുടെ പേര് പറഞ്ഞാൽ മതി.", "Mattoru bhaashayil samsaarikkanamenkil, aa bhaashayude peru paranjaal mathi."),
    "lang_switched": ("തീർച്ചയായും, നമുക്ക് മലയാളത്തിൽ സംസാരിക്കാം.", "Theerchayaayum, namukku Malayalathil samsaarikkaam."),
    "resume_bridge": ("ഞാൻ നിർത്തിയിടത്തുനിന്ന് തുടരാം:", "Njaan nirthiyidathuninnu thudaraam:"),
    "continue_check": ("നമുക്ക് തുടരാമോ?", "Namukku thudaraamo?"),
    "finish_notice_first": ("ഒരു നിമിഷം, ആദ്യം ഞാൻ അറിയിപ്പ് പൂർത്തിയാക്കട്ടെ.", "Oru nimisham, aadyam njaan ariyippu poorthiyaakkatte."),
    "side_future_call": ("അതെ, നിങ്ങൾ ആഗ്രഹിക്കുന്നെങ്കിൽ ഞങ്ങൾക്ക് വീണ്ടും വിളിക്കാം. എപ്പോൾ വേണമെങ്കിലും 'പിന്നെ വിളിക്കൂ' എന്ന് പറയാം.",
                         "Athe, ningal aagrahikkunnenkil njangalkku veendum vilikkaam. Eppol venamenkilum 'pinne vilikkoo' ennu parayaam."),
    "side_purpose": ("ഈ കോൾ {business}-നായി നിങ്ങളുടെ KYC വിവരങ്ങൾ സ്ഥിരീകരിക്കാൻ മാത്രമാണ്. "
                     "ഞങ്ങൾ ഒരിക്കലും നിങ്ങളുടെ ബാങ്ക് OTP, PIN അല്ലെങ്കിൽ പാസ്‌വേഡ് ചോദിക്കില്ല.",
                     "Ee call {business}-naayi ningalude KYC vivarangal sthireekarikkaan maathramaanu. "
                     "Njangal orikkalum ningalude bank OTP, PIN allenkil password chodikkilla."),
    "side_identity": ("ഞാൻ Astra, {business}-ന്റെ ഓട്ടോമേറ്റഡ് വോയ്‌സ് അസിസ്റ്റന്റ്. എപ്പോൾ വേണമെങ്കിലും ഒരു വ്യക്തിയോട് സംസാരിക്കാൻ ആവശ്യപ്പെടാം.",
                      "Njaan Astra, {business}-nte automated voice assistant. Eppol venamenkilum oru vyakthiyodu samsaarikkaan aavashyappedaam."),
    "side_how_long": ("ഇതിന് ഏകദേശം രണ്ട് മിനിറ്റ് എടുക്കും.", "Ithinu ekadesham randu minute edukkum."),
    "side_wait": ("തീർച്ചയായും, സാവകാശം മതി. തയ്യാറാകുമ്പോൾ 'തുടരൂ' എന്ന് പറയൂ.",
                  "Theerchayaayum, saavakaasham mathi. Thayyaaraakumbol 'thudaroo' ennu parayoo."),
    "side_other": ("ഈ കോളിൽ നിങ്ങളുടെ KYC വിവരങ്ങൾ സ്ഥിരീകരിക്കാൻ മാത്രമേ എനിക്ക് സഹായിക്കാനാകൂ. "
                   "മറ്റെന്തിനും ഒരു വ്യക്തിയോട് സംസാരിക്കാൻ ആവശ്യപ്പെടാം.",
                   "Ee callil ningalude KYC vivarangal sthireekarikkaan maathrame enikku sahaayikkaanaakoo. "
                   "Mattenthinum oru vyakthiyodu samsaarikkaan aavashyappedaam."),
    "resume_declined": ("കുഴപ്പമില്ല. പകരം ഞങ്ങൾ പിന്നീട് വിളിക്കട്ടേ?", "Kuzhappamilla. Pakaram njangal pinneedu vilikkatte?"),
    "emp_angry": ("ബുദ്ധിമുട്ടിന് ശരിക്കും ക്ഷമിക്കണം. ഞാൻ ഇത് വേഗം തീർക്കാം.", "Buddhimuttinu sharikkum kshamikkanam. Njaan ithu vegam theerkkaam."),
    "emp_worried": ("എനിക്ക് പൂർണ്ണമായി മനസ്സിലാകുന്നു. ഇത്തരം കോളുകളിൽ ശ്രദ്ധിക്കുന്നത് നല്ലതാണ്.",
                    "Enikku poornamaayi manassilaakunnu. Itharam callukalil shraddhikkunnathu nallathaanu."),
    "emp_confused": ("കുഴപ്പമില്ല, ഞാൻ കുറച്ചുകൂടി ലളിതമായി പറയാം.", "Kuzhappamilla, njaan kurachukoodi lalithamaayi parayaam."),
    "emp_busy": ("തീർച്ചയായും, ഞാൻ ചുരുക്കി പറയാം.", "Theerchayaayum, njaan churukki parayaam."),
    "emp_sad": ("അത് കേട്ടതിൽ വളരെ വിഷമമുണ്ട്. നമുക്ക് ഇത് മറ്റൊരു സമയത്ത് ചെയ്യാം. ഞാൻ പിന്നീട് വിളിക്കട്ടേ?",
                "Athu kettathil valare vishamamundu. Namukku ithu mattoru samayathu cheyyaam. Njaan pinneedu vilikkatte?"),
    "still_there": ("നിങ്ങൾ ലൈനിൽ ഉണ്ടോ? സാവകാശം പറഞ്ഞാൽ മതി, ഞാൻ കേൾക്കുന്നുണ്ട്.",
                    "Ningal lineil undo? Saavakaasham paranjaal mathi, njaan kelkkunnundu."),
    "options_offer": ("നിങ്ങളെ ശരിയായി സഹായിക്കണമെന്നുണ്ട്. "
                      "നമുക്ക് KYC തുടരാം, ഒരു ജീവനക്കാരനോട് നിങ്ങളെ വിളിക്കാൻ പറയാം, അല്ലെങ്കിൽ ഞാൻ പിന്നീട് വിളിക്കാം. "
                      "നിങ്ങൾക്ക് എന്താണ് വേണ്ടത്?",
                      "Ningale shariyaayi sahaayikkanamennundu. "
                      "Namukku KYC thudaraam, oru jeevanakkaaranodu ningale vilikkaan parayaam, allenkil njaan pinneedu vilikkaam. "
                      "Ningalkku enthaanu vendathu?"),
    "continue_check_2": ("ഇനി നമുക്ക് നിങ്ങളുടെ KYC-യിലേക്ക് തിരികെ പോകാമോ?", "Ini namukku ningalude KYC-yilekku thirike pokaamo?"),
    "continue_check_3": ("നിർത്തിയിടത്തുനിന്ന് തുടരാമോ?", "Nirthiyidathuninnu thudaraamo?"),
    "take_your_time": ("കുഴപ്പമില്ല, സാവകാശം മതി. തയ്യാറാകുമ്പോൾ 'തുടരൂ' എന്ന് പറഞ്ഞാൽ മതി.",
                       "Kuzhappamilla, saavakaasham mathi. Thayyaaraakumbol 'thudaroo' ennu paranjaal mathi."),
    "kb_which_details": ("കുറച്ച് ചെറിയ കാര്യങ്ങൾ മാത്രം: നിങ്ങളുടെ ജനനത്തീയതി, SMS വഴി അയയ്ക്കുന്ന 4 അക്ക കോഡ്, പിന്നെ പേരും വിലാസവും ഒത്തുനോക്കൽ. "
                         "വേറൊന്നുമില്ല, ബാങ്ക് വിവരങ്ങൾ ഒരിക്കലും ചോദിക്കില്ല.",
                         "Kurachu cheriya kaaryangal maathram: ningalude jananatheeyathi, SMS vazhi ayaykkunna 4 akka code, pinne perum vilaasavum othunokkal. "
                         "Veronnumilla, bank vivarangal orikkalum chodikkilla."),
    "kb_why_kyc": ("KYC നിയമങ്ങൾ പ്രകാരം ധനകാര്യ സ്ഥാപനങ്ങൾ ഉപഭോക്തൃ വിവരങ്ങൾ പുതുക്കി സൂക്ഷിക്കണം. "
                   "ഇത് നിങ്ങളുടെ അക്കൗണ്ട് സജീവമായും ദുരുപയോഗത്തിൽ നിന്ന് സുരക്ഷിതമായും നിലനിർത്തുന്നു.",
                   "KYC niyamangal prakaaram dhanakaarya sthaapanangal upabhokthru vivarangal puthukki sookshikkanam. "
                   "Ithu ningalude account sajeevamaayum durupayogathil ninnu surakshithamaayum nilanirthunnu."),
    "kb_if_not_done": ("വിവരങ്ങൾ സ്ഥിരീകരിച്ചില്ലെങ്കിൽ, പുതുക്കുന്നതുവരെ നിങ്ങളുടെ അക്കൗണ്ട് തടഞ്ഞുവെച്ചേക്കാം. ഇപ്പോൾ ഇതിന് രണ്ട് മിനിറ്റ് മാത്രം മതി.",
                       "Vivarangal sthireekarichillenkil, puthukkunnathuvare ningalude account thadanjuvechekkaam. Ippol ithinu randu minute maathram mathi."),
    "kb_cost": ("ഇതിന് ഒരു ഫീസും ഇല്ല. ഈ കോളിൽ ഞങ്ങൾ ഒരിക്കലും പണം അടയ്ക്കാൻ ആവശ്യപ്പെടില്ല.",
                "Ithinu oru feesum illa. Ee callil njangal orikkalum panam adaykkaan aavashyappedilla."),
    "kb_number_source": ("ഇത് നിങ്ങളുടെ {business} അക്കൗണ്ടിൽ രജിസ്റ്റർ ചെയ്ത മൊബൈൽ നമ്പറാണ്.",
                         "Ithu ningalude {business} accountil register cheytha mobile numberaanu."),
    "kb_branch": ("അതെ, തിരിച്ചറിയൽ രേഖയുമായി ബ്രാഞ്ചിലും പോകാം. ഈ കോൾ നിങ്ങളുടെ യാത്ര ലാഭിക്കുന്നു എന്ന് മാത്രം.",
                  "Athe, thiricharival rekhayumaayi branchilum pokaam. Ee call ningalude yaathra laabhikkunnu ennu maathram."),
    "kb_data_safety": ("നിങ്ങളുടെ വിവരങ്ങൾ {business}-ന്റെ പക്കൽ മാത്രമേ ഉള്ളൂ, അവ എൻക്രിപ്റ്റ് ചെയ്ത് സൂക്ഷിക്കുന്നു, നിശ്ചിത കാലത്തിന് ശേഷം റെക്കോർഡിംഗ് ഇല്ലാതാക്കുന്നു.",
                       "Ningalude vivarangal {business}-nte pakkal maathrame ulloo, ava encrypt cheythu sookshikkunnu, nishchitha kaalathinu shesham recording illaathaakkunnu."),
    "kb_sms_code": ("ഈ കോളിനിടെ {business}-ൽ നിന്ന് വരുന്ന SMS-ലെ 4 അക്ക നമ്പറാണ് കോഡ്. "
                    "ഈ ഫോൺ നിങ്ങളുടേതാണെന്ന് തെളിയിക്കാൻ മാത്രമാണിത്. ഇതുവരെ വന്നിട്ടില്ലെങ്കിൽ, ദയവായി കുറച്ച് സെക്കൻഡ് കാത്തിരിക്കൂ.",
                    "Ee callinide {business}-il ninnu varunna SMS-le 4 akka numberaanu code. "
                    "Ee phone ningaludethaanennu theliyikkaan maathramaanithu. Ithuvare vannittillenkil, dayavaayi kurachu second kaathirikkoo."),
    "kb_how_are_you": ("എനിക്ക് സുഖമാണ്, ചോദിച്ചതിന് നന്ദി!", "Enikku sukhamaanu, chodichathinu nandi!"),
    "kb_thanks": ("സന്തോഷം, നന്ദി!", "Santhosham, nandi!"),
    "kb_time": ("ഇപ്പോൾ സമയം {value} ആണ്.", "Ippol samayam {value} aanu."),
    "kb_unknown": ("നല്ല ചോദ്യം, പക്ഷേ ഈ കോളിൽ എനിക്ക് അത് നോക്കാൻ കഴിയില്ല. ഇന്ന് ഞാൻ നിങ്ങളുടെ KYC-ക്ക് സഹായിക്കാൻ മാത്രമാണ്.",
                   "Nalla chodyam, pakshe ee callil enikku athu nokkaan kazhiyilla. Innu njaan ningalude KYC-kku sahaayikkaan maathramaanu."),
}

# ---------------------------------------------------------------- numbers
# 21-99 are a tens stem + unit, with a "യ" glide before vowel-initial units:
# ഇരുപത്തി + ഒന്ന് = ഇരുപത്തിയൊന്ന് (21), ഇരുപത്തി + രണ്ട് = ഇരുപത്തിരണ്ട് (22).
_UNITS = [(0, "പൂജ്യം", ""), (1, "ഒന്ന്", "onnu"), (2, "രണ്ട്", "randu"), (3, "മൂന്ന്", "moonnu"), (4, "നാല്", "naalu"),
          (5, "അഞ്ച്", "anchu"), (6, "ആറ്", "aaru"), (7, "ഏഴ്", "ezhu"), (8, "എട്ട്", "ettu"), (9, "ഒമ്പത്", "ombathu")]
_TEENS = [(10, "പത്ത്", "pathu"), (11, "പതിനൊന്ന്", "pathinonnu"), (12, "പന്ത്രണ്ട്", "panthrandu"),
          (13, "പതിമൂന്ന്", "pathimoonnu"), (14, "പതിനാല്", "pathinaalu"), (15, "പതിനഞ്ച്", "pathinanchu"),
          (16, "പതിനാറ്", "pathinaaru"), (17, "പതിനേഴ്", "pathinezhu"), (18, "പതിനെട്ട്", "pathinettu"),
          (19, "പത്തൊമ്പത്", "pathombathu")]
_TENS = [(20, "ഇരുപത്", "ഇരുപത്തി", "irupathu"), (30, "മുപ്പത്", "മുപ്പത്തി", "muppathu"),
         (40, "നാൽപ്പത്", "നാൽപ്പത്തി", "naalppathu"), (50, "അമ്പത്", "അമ്പത്തി", "ambathu"),
         (60, "അറുപത്", "അറുപത്തി", "arupathu"), (70, "എഴുപത്", "എഴുപത്തി", "ezhupathu"),
         (80, "എൺപത്", "എൺപത്തി", "enpathu"), (90, "തൊണ്ണൂറ്", "തൊണ്ണൂറ്റി", "thonnooru")]
_VOWEL_SIGN = {"ഒ": "ൊ", "ആ": "ാ", "ഏ": "േ", "എ": "െ", "അ": ""}

NUMBERS: dict[str, int] = {"ഒൻപത്": 9, "നാല്പത്": 40, "നാല്പത്തി": 40, "പൂജ്യം": 0}
for _v, _w, _r in _UNITS + _TEENS:
    NUMBERS[_w] = _v
for _t, _full, _stem, _r in _TENS:
    NUMBERS[_full] = _t
    NUMBERS[_stem] = _t          # "ഇരുപത്തി" alone, before a separately written unit
    for _u, _uw, _ur in _UNITS[1:]:
        if _uw[0] in _VOWEL_SIGN:
            NUMBERS[_stem + "യ" + _VOWEL_SIGN[_uw[0]] + _uw[1:]] = _t + _u   # ഇരുപത്തിയൊന്ന്
            NUMBERS[_stem + _uw] = _t + _u                                  # ഇരുപത്തിഒന്ന് (as STT may write it)
        else:
            NUMBERS[_stem + _uw] = _t + _u                                  # ഇരുപത്തിരണ്ട്
# Years: "ആയിരത്തി തൊള്ളായിരത്തി എഴുപത്തിയെട്ട്" (1978), "രണ്ടായിരത്തി അഞ്ച്" (2005).
HUNDREDS = {"നൂറ്": 100, "നൂറ്റി": 100, "ഇരുന്നൂറ്": 200, "മുന്നൂറ്": 300, "നാനൂറ്": 400, "അഞ്ഞൂറ്": 500,
            "അറുനൂറ്": 600, "എഴുനൂറ്": 700, "എണ്ണൂറ്": 800, "തൊള്ളായിരം": 900, "തൊള്ളായിരത്തി": 900,
            "രണ്ടായിരം": 2000, "രണ്ടായിരത്തി": 2000, "thollaayirathi": 900, "randaayirathi": 2000}
SCALE_100: set = set()
SCALE_1000 = {"ആയിരം", "ആയിരത്തി", "aayirathi"}

WORDS = {
    "yes": {"അതെ", "ശരി", "ഉവ്വ്", "ശരിയാണ്", "തീർച്ചയായും", "athe", "shari", "sheri", "uvvu", "shariyaanu"},
    "no": {"അല്ല", "ഇല്ല", "വേണ്ട", "തെറ്റ്", "തെറ്റാണ്", "alla", "venda", "thettu"},
    "no_suffix": ("ില്ല", "യല്ല"),     # അറിയില്ല, ശരിയല്ല (but not നല്ല = good)
    "stop": {"നിർത്തൂ", "നിർത്തുക", "നിർത്ത്", "മതി", "വെക്കൂ", "വെക്കുന്നു", "nirthoo", "nirthu", "mathi"},
    "stop_ok": {"ഈ", "ഇപ്പോൾ", "ചെയ്യൂ", "ippol"},
    "human": {"മനുഷ്യൻ", "മനുഷ്യനോട്", "ആളോട്", "ജീവനക്കാരൻ", "ഉദ്യോഗസ്ഥൻ", "manushyan", "jeevanakkaaran"},
    "human_prefix": ("മനുഷ്യ", "ജീവനക്കാര", "ഉദ്യോഗസ്ഥ"),
    "repeat": {"എന്ത്", "എന്താ", "വീണ്ടും", "ഒന്നുകൂടി", "entha", "veendum"},
    "lang_name": {"malayalam", "മലയാളം", "മലയാളത്തിൽ", "मलयालम", "ಮಲಯಾಳಂ", "மலையாளம்", "మలయాళం"},
    "lang_prefix": "മലയാള",
    "hints": {"athe", "alla", "ente", "enikku", "ningal", "ningalude", "sheri", "venda", "parayoo", "aanu"},
    "later": {"പിന്നെ", "പിന്നീട്", "നാളെ", "വൈകിട്ട്", "pinne"},
    "busy_word": {"തിരക്ക്", "തിരക്കിലാണ്", "thirakku", "thirakkilaanu"},
    "call_words": {"വിളിക്കൂ", "വിളിക്കാം", "വിളിക്കുമോ", "vilikkoo", "vilikku"},
    "helper": {"മകൻ", "മകൾ", "ഭാര്യ", "ഭർത്താവ്", "ചേട്ടൻ", "അനിയൻ", "ചേച്ചി", "അച്ഛൻ", "അമ്മ",
               "makan", "makal", "bharya", "chettan", "chechi"},
    "backchannel": {"ഉം", "ങും", "ശരി", "അതെ"},
    "continue": {"തുടരൂ", "തുടരാം", "തുടരുക", "പറയൂ", "thudaroo", "thudaraam", "parayoo"},
    "q_any": {"എന്ത്", "എന്താണ്", "എന്തിന്", "എന്തിനാ", "എപ്പോൾ", "ആര്", "ആരാണ്", "എങ്ങനെ", "എവിടെ", "എത്ര",
              "enthinu", "eppol", "aaraanu", "engane", "evide", "ethra"},
    "q_suffix": ("ോ",),               # വിളിക്കുമോ, ശരിയാണോ
    "q_verbs": {"വിളിക്കുമോ", "വരുമോ", "vilikkumo", "varumo"},
    "bot": {"റോബോട്ട്", "യന്ത്രം"},
    "who": {"ആര്", "ആരാണ്", "aaraanu"},
    "purpose": {"എന്തിന്", "എന്തിനാ", "എന്തിനാണ്", "enthinu"},
    "safety": {"തട്ടിപ്പ്", "വ്യാജം", "thattippu"},
    "again": {"നാളെ", "വീണ്ടും", "പിന്നെ", "veendum", "pinne"},
    "come": {"വരുമോ", "varumo"},
    "time": {"സമയം", "മിനിറ്റ്", "നേരം", "samayam"},
    "how_much": {"എത്ര", "ethra"},
    "wait": {"നിൽക്കൂ", "നിമിഷം", "കാത്തിരിക്കൂ", "nilkkoo", "nimisham"},
    "slow": {"പതുക്കെ", "സാവധാനം", "സാവകാശം", "pathukke", "saavadhaanam"},
    "you": {"നിങ്ങൾ", "താങ്കൾ", "ningal"},
    "lead_fillers": {"എന്റെ", "പേര്", "വിലാസം", "ente", "vilaasam"},
    "trail_fillers": {"ആണ്", "aanu"},
    "loans": {"കോൾ": "call", "ഡീറ്റെയിൽസ്": "details", "ഓക്കെ": "ok", "ഓക്കേ": "ok", "യെസ്": "yes", "നോ": "no",
              "മെസ്സേജ്": "message", "മെസേജ്": "message", "കോഡ്": "code", "ഫ്രോഡ്": "fraud", "ടൈം": "time",
              "ബാങ്ക്": "bank", "ബിസി": "busy", "വെയിറ്റ്": "wait", "സോറി": "sorry", "പ്ലീസ്": "please", "കട്ട്": "cut",
              "താങ്ക്സ്": "thanks", "ഫോൺ": "phone", "നമ്പർ": "number", "ഡാറ്റ": "data", "ബ്രാഞ്ച്": "branch",
              "കണ്ടിന്യൂ": "continue", "കെവൈസി": "kyc", "ഹലോ": "hello"},
    "angry": {"ദേഷ്യം", "ശല്യം", "deshyam", "shalyam"},
    "worried": {"പേടി", "തട്ടിപ്പ്", "pedi"},
    "confused": set(),
    "confused_always": {"മനസ്സിലായില്ല", "മനസ്സിലാകുന്നില്ല", "manassilaayilla"},
    "busy": {"തിരക്ക്", "തിരക്കിലാണ്", "വേഗം", "ഡ്രൈവിംഗ്", "vegam"},
    "sad": {"ആശുപത്രി", "ആശുപത്രിയിൽ", "അസുഖം", "മരിച്ചു", "അപകടം", "ഓപ്പറേഷൻ", "aashupathri", "asukham"},
    "details": {"വിവരങ്ങൾ", "വിവരം", "vivarangal"},
    "need": {"വേണം", "വേണ്ടത്", "എന്ത്", "venam"},
    "kyc_why": {"എന്തിന്", "നിർബന്ധം", "ആവശ്യം", "nirbandham"},
    "happen": {"സംഭവിക്കും", "എന്താകും", "sambhavikkum"},
    "money": {"പണം", "ഫീസ്", "ചാർജ്", "കാശ്", "kaashu"},
    "fee": {"ഫീസ്", "ചാർജ്"},
    "number": set(),
    "from_where": {"എവിടെ", "കിട്ടി", "എങ്ങനെ", "kitti", "evide"},
    "branch": {"ശാഖ", "ഓഫീസ്"},
    "data": set(),
    "sms": set(),
    "not_come": {"വന്നില്ല", "കിട്ടിയില്ല", "vannilla", "kittiyilla"},
    "thanks": {"നന്ദി", "nandi"},
    "if": set(),
}
SCOPED = {
    "numbers": {"onnu": 1, "randu": 2, "moonnu": 3, "anchu": 5, "ombathu": 9, "pathu": 10, "irupathu": 20, "muppathu": 30},
}
HOW_ARE_YOU = [("സുഖമാണോ",), ("സുഖം", "ആണോ"), ("sukhamaano",), ("sukhamano",)]
