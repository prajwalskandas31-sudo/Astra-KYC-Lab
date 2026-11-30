"""Agent lines in English, Hindi, Kannada, Tamil and Telugu.

Each Indic line has a native-script version (shown as a caption and spoken by a
native voice) and a romanised version. The romanised one is spoken by an
Indian-English voice when the browser has no voice for that language, so the
demo still sounds right on any machine with no keys set.

NATIVE REVIEW: the Hindi and Kannada lines were written by the team; the Tamil
and Telugu lines are new. None of the safety / consent / privacy lines have yet
been checked by a native speaker. `REVIEW` records that status, the staff
"Language review" page lists every line, and docs/LANGUAGE_REVIEW.md has the
sign-off sheet. Do not use a language on real customers until it is signed off.
"""

LANGS = ("en", "hi", "kn", "ta", "te")
LANG_NAMES = {"en": "English", "hi": "Hindi", "kn": "Kannada", "ta": "Tamil", "te": "Telugu"}
SPEECH_LOCALES = {"en": "en-IN", "hi": "hi-IN", "kn": "kn-IN", "ta": "ta-IN", "te": "te-IN"}

# Which lines must be checked by a native speaker before going live.
SAFETY_KEYS = ("safety_notice", "privacy_notice", "consent_ask", "otp_ask", "helper_ask", "helper_noted", "stopped")
REVIEW = {
    "en": "source text",
    "hi": "pending native-speaker review",
    "kn": "pending native-speaker review",
    "ta": "pending native-speaker review (new)",
    "te": "pending native-speaker review (new)",
}

# key -> lang -> (native, roman). English uses the same text for both.
P: dict = {
    "greeting": {
        "en": ("Hello {name}, this is Astra, the voice assistant from {business}.",) * 2,
        "hi": ("नमस्ते {name} जी, मैं {business} की ओर से Astra बोल रही हूँ।",
               "Namaste {name} ji, main {business} ki or se Astra bol rahi hoon."),
        "kn": ("ನಮಸ್ಕಾರ {name} ಅವರೇ, ನಾನು {business} ಕಡೆಯಿಂದ Astra ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ.",
               "Namaskara {name} avare, naanu {business} kadeyinda Astra maatanaaduttiddene."),
        "ta": ("வணக்கம் {name} அவர்களே, நான் {business} சார்பில் Astra பேசுகிறேன்.",
               "Vanakkam {name} avargale, naan {business} saarbil Astra pesugiren."),
        "te": ("నమస్కారం {name} గారు, నేను {business} తరఫున Astra మాట్లాడుతున్నాను.",
               "Namaskaaram {name} gaaru, nenu {business} taraphuna Astra maatlaadutunnaanu."),
    },
    "safety_notice": {
        "en": ("For your safety: we will never ask for a bank OTP, PIN, password or full card number. "
               "The only code we ask for is the {business} call code we send during this call. "
               "You can hang up at any time and call us back on the number in our SMS, or ask for a person.",) * 2,
        "hi": ("आपकी सुरक्षा के लिए: हम आपसे कभी बैंक OTP, PIN, पासवर्ड या पूरा कार्ड नंबर नहीं माँगेंगे। "
               "हम सिर्फ़ वही {business} कॉल कोड पूछेंगे जो इसी कॉल के दौरान भेजा जाएगा। "
               "आप कभी भी कॉल काट सकते हैं और हमारे SMS वाले नंबर पर वापस कॉल कर सकते हैं, या किसी इंसान से बात करने को कह सकते हैं।",
               "Aapki suraksha ke liye: hum aapse kabhi bank OTP, PIN, password ya poora card number nahin maangenge. "
               "Hum sirf wahi {business} call code poochhenge jo isi call ke dauraan bheja jaayega. "
               "Aap kabhi bhi call kaat sakte hain aur hamare SMS wale number par wapas call kar sakte hain, ya kisi insaan se baat karne ko keh sakte hain."),
        "kn": ("ನಿಮ್ಮ ಸುರಕ್ಷತೆಗಾಗಿ: ನಾವು ನಿಮ್ಮ ಬ್ಯಾಂಕ್ OTP, PIN, ಪಾಸ್‌ವರ್ಡ್ ಅಥವಾ ಪೂರ್ಣ ಕಾರ್ಡ್ ಸಂಖ್ಯೆಯನ್ನು ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ. "
               "ಈ ಕರೆಯ ಸಮಯದಲ್ಲಿ ನಾವು ಕಳುಹಿಸುವ {business} ಕರೆ ಕೋಡ್ ಅನ್ನು ಮಾತ್ರ ಕೇಳುತ್ತೇವೆ. "
               "ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ಕರೆ ಕಡಿತಗೊಳಿಸಿ, ನಮ್ಮ SMS ನಲ್ಲಿರುವ ಸಂಖ್ಯೆಗೆ ಮರಳಿ ಕರೆ ಮಾಡಬಹುದು, ಅಥವಾ ವ್ಯಕ್ತಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು ಕೇಳಬಹುದು.",
               "Nimma surakshategaagi: naavu nimma bank OTP, PIN, password athava poorna card sankhyeyannu endigu keluvudilla. "
               "Ee kareya samayadalli naavu kaluhisuva {business} kare code annu maatra kelutteve. "
               "Neevu yaavaaga bekaadaru kare kaditagolisi, namma SMS nalliruva sankhyege marali kare maadabahudu, athava vyaktiyondige maatanaadalu kelabahudu."),
        "ta": ("உங்கள் பாதுகாப்புக்காக: வங்கி OTP, PIN, கடவுச்சொல் அல்லது முழு கார்டு எண்ணை நாங்கள் ஒருபோதும் கேட்க மாட்டோம். "
               "இந்த அழைப்பின் போது நாங்கள் அனுப்பும் {business} அழைப்புக் குறியீட்டை மட்டுமே கேட்போம். "
               "எப்போது வேண்டுமானாலும் அழைப்பைத் துண்டித்து, எங்கள் SMS-இல் உள்ள எண்ணுக்கு மீண்டும் அழைக்கலாம், அல்லது ஒரு நபரிடம் பேசக் கேட்கலாம்.",
               "Ungal paadhukaappukkaaga: vangi OTP, PIN, kadavuchol allathu muzhu card ennai naangal orupothum ketka maattom. "
               "Indha azhaippin pothu naangal anuppum {business} azhaippu kuriyeettai mattume ketpom. "
               "Eppothu vendumaanaalum azhaippai thundiththu, engal SMS-il ulla ennukku meendum azhaikkalaam, allathu oru nabaridam pesa ketkalaam."),
        "te": ("మీ భద్రత కోసం: మేము ఎప్పుడూ బ్యాంక్ OTP, PIN, పాస్‌వర్డ్ లేదా పూర్తి కార్డ్ నంబర్ అడగము. "
               "ఈ కాల్ సమయంలో మేము పంపే {business} కాల్ కోడ్ మాత్రమే అడుగుతాము. "
               "మీరు ఎప్పుడైనా కాల్ కట్ చేసి, మా SMS లోని నంబర్‌కు తిరిగి కాల్ చేయవచ్చు, లేదా ఒక వ్యక్తితో మాట్లాడాలని అడగవచ్చు.",
               "Mee bhadrata kosam: memu eppudoo bank OTP, PIN, password leda poorti card number adagamu. "
               "Ee call samayamlo memu pampe {business} call code maatrame adugutaamu. "
               "Meeru eppudainaa call cut chesi, maa SMS loni number ku tirigi call cheyavachchu, leda oka vyaktito maatlaadaalani adagavachchu."),
    },
    # DPDP Act 2023 notice: purpose, retention, grievance contact, right to stop.
    "privacy_notice": {
        "en": ("This call is recorded. Purpose: to confirm your KYC details for {business}. "
               "We keep the recording for {retention} days and then delete it. "
               "For complaints, contact our grievance officer at {grievance}. "
               "You can stop at any time by saying stop. You can also say slowly, or call me later.",) * 2,
        "hi": ("यह कॉल रिकॉर्ड की जा रही है। उद्देश्य: {business} के लिए आपकी KYC जानकारी की पुष्टि करना। "
               "हम रिकॉर्डिंग {retention} दिन तक रखते हैं, फिर उसे मिटा देते हैं। "
               "शिकायत के लिए हमारे शिकायत अधिकारी से {grievance} पर संपर्क करें। "
               "आप कभी भी 'बंद करो' कहकर कॉल रोक सकते हैं। आप 'धीरे बोलिए' या 'बाद में कॉल करो' भी कह सकते हैं।",
               "Yeh call record ki ja rahi hai. Uddeshya: {business} ke liye aapki KYC jaankari ki pushti karna. "
               "Hum recording {retention} din tak rakhte hain, phir use mita dete hain. "
               "Shikayat ke liye hamare shikayat adhikari se {grievance} par sampark karein. "
               "Aap kabhi bhi 'band karo' kehkar call rok sakte hain. Aap 'dheere boliye' ya 'baad mein call karo' bhi keh sakte hain."),
        "kn": ("ಈ ಕರೆಯನ್ನು ರೆಕಾರ್ಡ್ ಮಾಡಲಾಗುತ್ತಿದೆ. ಉದ್ದೇಶ: {business} ಗಾಗಿ ನಿಮ್ಮ KYC ವಿವರಗಳನ್ನು ದೃಢೀಕರಿಸುವುದು. "
               "ನಾವು ರೆಕಾರ್ಡಿಂಗ್ ಅನ್ನು {retention} ದಿನಗಳವರೆಗೆ ಇಟ್ಟುಕೊಂಡು ನಂತರ ಅಳಿಸುತ್ತೇವೆ. "
               "ದೂರುಗಳಿಗಾಗಿ ನಮ್ಮ ಕುಂದುಕೊರತೆ ಅಧಿಕಾರಿಯನ್ನು {grievance} ನಲ್ಲಿ ಸಂಪರ್ಕಿಸಿ. "
               "ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ 'ನಿಲ್ಲಿಸಿ' ಎಂದು ಹೇಳಿ ಕರೆಯನ್ನು ನಿಲ್ಲಿಸಬಹುದು. 'ನಿಧಾನವಾಗಿ' ಅಥವಾ 'ಆಮೇಲೆ ಕರೆ ಮಾಡಿ' ಎಂದೂ ಹೇಳಬಹುದು.",
               "Ee kareyannu record maadalaaguttide. Uddesha: {business} gaagi nimma KYC vivaragalannu dhrudheekarisuvudu. "
               "Naavu recording annu {retention} dinagalavarege ittukondu nantara alisutteve. "
               "Doorugaligaagi namma kundukorate adhikariyannu {grievance} nalli samparkisi. "
               "Neevu yaavaaga bekaadaru 'nillisi' endu heli kareyannu nillisabahudu. 'Nidhaanavaagi' athava 'aamele kare maadi' endoo helabahudu."),
        "ta": ("இந்த அழைப்பு பதிவு செய்யப்படுகிறது. நோக்கம்: {business} க்காக உங்கள் KYC விவரங்களை உறுதிப்படுத்துவது. "
               "பதிவை {retention} நாட்கள் வைத்திருந்து பின்னர் நீக்குவோம். "
               "புகார்களுக்கு எங்கள் குறைதீர் அலுவலரை {grievance} இல் தொடர்பு கொள்ளுங்கள். "
               "எப்போது வேண்டுமானாலும் 'நிறுத்துங்கள்' என்று சொல்லி அழைப்பை நிறுத்தலாம். 'மெதுவாக' அல்லது 'பிறகு அழையுங்கள்' என்றும் சொல்லலாம்.",
               "Indha azhaippu pathivu seyyappadugiradhu. Nokkam: {business} kkaaga ungal KYC vivarangalai urudhippaduththuvadhu. "
               "Pathivai {retention} naatkal vaiththirundhu pinnar neekkuvom. "
               "Pugaargalukku engal kuraitheer aluvalarai {grievance} il thodarbu kollungal. "
               "Eppothu vendumaanaalum 'nirutthungal' endru solli azhaippai niruththalaam. 'Medhuvaaga' allathu 'piragu azhaiyungal' endrum sollalaam."),
        "te": ("ఈ కాల్ రికార్డ్ చేయబడుతోంది. ఉద్దేశ్యం: {business} కోసం మీ KYC వివరాలను నిర్ధారించడం. "
               "రికార్డింగ్‌ను {retention} రోజులు ఉంచి, తర్వాత తొలగిస్తాము. "
               "ఫిర్యాదుల కోసం మా ఫిర్యాదుల అధికారిని {grievance} లో సంప్రదించండి. "
               "మీరు ఎప్పుడైనా 'ఆపండి' అని చెప్పి కాల్ ఆపవచ్చు. 'నెమ్మదిగా' లేదా 'తర్వాత కాల్ చేయండి' అని కూడా చెప్పవచ్చు.",
               "Ee call record cheyabadutondi. Uddeshyam: {business} kosam mee KYC vivaraalanu nirdhaarinchadam. "
               "Recording nu {retention} rojulu unchi, tarvaata tolagistaamu. "
               "Firyaadula kosam maa firyaadula adhikaarini {grievance} lo sampradinchandi. "
               "Meeru eppudainaa 'aapandi' ani cheppi call aapavachchu. 'Nemmadigaa' leda 'tarvaata call cheyandi' ani kooda cheppavachchu."),
    },
    "consent_ask": {
        "en": ("Do you agree to continue this recorded call? Please say yes or no.",) * 2,
        "hi": ("क्या आप इस रिकॉर्ड की जा रही कॉल को जारी रखने के लिए सहमत हैं? कृपया हाँ या ना बोलिए।",
               "Kya aap is record ki ja rahi call ko jaari rakhne ke liye sahmat hain? Kripya haan ya na boliye."),
        "kn": ("ಈ ರೆಕಾರ್ಡ್ ಆಗುತ್ತಿರುವ ಕರೆಯನ್ನು ಮುಂದುವರಿಸಲು ನೀವು ಒಪ್ಪುತ್ತೀರಾ? ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
               "Ee record aaguttiruva kareyannu munduvarisalu neevu opputteera? Dayavittu houdu athava illa endu heli."),
        "ta": ("பதிவு செய்யப்படும் இந்த அழைப்பைத் தொடர நீங்கள் ஒப்புக்கொள்கிறீர்களா? ஆமாம் அல்லது இல்லை என்று சொல்லுங்கள்.",
               "Pathivu seyyappadum indha azhaippai thodara neengal oppukkolgireergalaa? Aamaam allathu illai endru sollungal."),
        "te": ("రికార్డ్ అవుతున్న ఈ కాల్‌ను కొనసాగించడానికి మీరు అంగీకరిస్తారా? దయచేసి అవును లేదా కాదు అని చెప్పండి.",
               "Record avutunna ee call nu konasaaginchadaaniki meeru angeekaristaaraa? Dayachesi avunu leda kaadu ani cheppandi."),
    },
    "helper_ask": {
        "en": ("Is anyone helping you on this call, such as a family member? Please say yes or no.",) * 2,
        "hi": ("क्या इस कॉल पर कोई आपकी मदद कर रहा है, जैसे परिवार का कोई सदस्य? कृपया हाँ या ना बोलिए।",
               "Kya is call par koi aapki madad kar raha hai, jaise parivaar ka koi sadasya? Kripya haan ya na boliye."),
        "kn": ("ಈ ಕರೆಯಲ್ಲಿ ಯಾರಾದರೂ ನಿಮಗೆ ಸಹಾಯ ಮಾಡುತ್ತಿದ್ದಾರಾ, ಉದಾಹರಣೆಗೆ ಕುಟುಂಬದವರು? ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
               "Ee kareyalli yaaraadaroo nimage sahaaya maaduttiddaaraa, udaaharanege kutumbadavaru? Dayavittu houdu athava illa endu heli."),
        "ta": ("இந்த அழைப்பில் குடும்ப உறுப்பினர் போல யாராவது உங்களுக்கு உதவுகிறார்களா? ஆமாம் அல்லது இல்லை என்று சொல்லுங்கள்.",
               "Indha azhaippil kudumba uruppinar pola yaaraavadhu ungalukku udhavugiraargalaa? Aamaam allathu illai endru sollungal."),
        "te": ("ఈ కాల్‌లో కుటుంబ సభ్యులు వంటి ఎవరైనా మీకు సహాయం చేస్తున్నారా? దయచేసి అవును లేదా కాదు అని చెప్పండి.",
               "Ee call lo kutumba sabhyulu vanti evarainaa meeku sahaayam chestunnaaraa? Dayachesi avunu leda kaadu ani cheppandi."),
    },
    "helper_noted": {
        "en": ("Thank you. The helper may stay on the call, but the answers must come from {name}. "
               "We will also send a code to {name}'s registered phone.",) * 2,
        "hi": ("धन्यवाद। मदद करने वाले कॉल पर रह सकते हैं, लेकिन जवाब {name} जी को ही देने होंगे। हम {name} जी के रजिस्टर्ड फ़ोन पर एक कोड भी भेजेंगे।",
               "Dhanyavaad. Madad karne waale call par reh sakte hain, lekin jawaab {name} ji ko hi dene honge. Hum {name} ji ke registered phone par ek code bhi bhejenge."),
        "kn": ("ಧನ್ಯವಾದಗಳು. ಸಹಾಯ ಮಾಡುವವರು ಕರೆಯಲ್ಲಿ ಇರಬಹುದು, ಆದರೆ ಉತ್ತರಗಳನ್ನು {name} ಅವರೇ ಕೊಡಬೇಕು. {name} ಅವರ ನೋಂದಾಯಿತ ಫೋನ್‌ಗೆ ಒಂದು ಕೋಡ್ ಕೂಡ ಕಳುಹಿಸುತ್ತೇವೆ.",
               "Dhanyavaadagalu. Sahaaya maaduvavaru kareyalli irabahudu, aadare uttaragalannu {name} avare kodabeku. {name} avara nondaayita phone ge ondu code kooda kaluhisutteve."),
        "ta": ("நன்றி. உதவுபவர் அழைப்பில் இருக்கலாம், ஆனால் பதில்களை {name} அவர்களே சொல்ல வேண்டும். {name} அவர்களின் பதிவு செய்த தொலைபேசிக்கு ஒரு குறியீட்டையும் அனுப்புவோம்.",
               "Nandri. Udhavubavar azhaippil irukkalaam, aanaal badhilgalai {name} avargale solla vendum. {name} avargalin pathivu seydha tholaipesikku oru kuriyeettaiyum anuppuvom."),
        "te": ("ధన్యవాదాలు. సహాయం చేసేవారు కాల్‌లో ఉండవచ్చు, కానీ సమాధానాలు {name} గారే చెప్పాలి. {name} గారి నమోదు చేసిన ఫోన్‌కు ఒక కోడ్ కూడా పంపుతాము.",
               "Dhanyavaadaalu. Sahaayam chesevaaru call lo undavachchu, kaanee samaadhaanaalu {name} gaare cheppaali. {name} gaari namodu chesina phone ku oka code kooda pamputaamu."),
    },
    "yesno_only": {
        "en": ("Please just say yes, or no.",) * 2,
        "hi": ("कृपया सिर्फ़ हाँ या ना बोलिए।", "Kripya sirf haan ya na boliye."),
        "kn": ("ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಮಾತ್ರ ಹೇಳಿ.", "Dayavittu houdu athava illa endu maatra heli."),
        "ta": ("தயவுசெய்து ஆமாம் அல்லது இல்லை என்று மட்டும் சொல்லுங்கள்.", "Thayavuseydhu aamaam allathu illai endru mattum sollungal."),
        "te": ("దయచేసి అవును లేదా కాదు అని మాత్రమే చెప్పండి.", "Dayachesi avunu leda kaadu ani maatrame cheppandi."),
    },
    "refused": {
        "en": ("No problem, we will not continue. Thank you for your time. Goodbye.",) * 2,
        "hi": ("कोई बात नहीं, हम आगे नहीं बढ़ेंगे। आपके समय के लिए धन्यवाद। नमस्ते।",
               "Koi baat nahin, hum aage nahin badhenge. Aapke samay ke liye dhanyavaad. Namaste."),
        "kn": ("ಪರವಾಗಿಲ್ಲ, ನಾವು ಮುಂದುವರಿಸುವುದಿಲ್ಲ. ನಿಮ್ಮ ಸಮಯಕ್ಕೆ ಧನ್ಯವಾದಗಳು.",
               "Paravaagilla, naavu munduvarisuvudilla. Nimma samayakke dhanyavaadagalu."),
        "ta": ("பரவாயில்லை, நாங்கள் தொடர மாட்டோம். உங்கள் நேரத்திற்கு நன்றி. வணக்கம்.",
               "Paravaayillai, naangal thodara maattom. Ungal nerathirku nandri. Vanakkam."),
        "te": ("పర్వాలేదు, మేము కొనసాగించము. మీ సమయానికి ధన్యవాదాలు. నమస్కారం.",
               "Parvaaledu, memu konasaaginchamu. Mee samayaaniki dhanyavaadaalu. Namaskaaram."),
    },
    "stopped": {
        "en": ("Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye.",) * 2,
        "hi": ("ठीक है, मैंने कॉल रोक दी है। अब कुछ नहीं पूछा जाएगा। धन्यवाद, नमस्ते।",
               "Theek hai, maine call rok di hai. Ab kuch nahin poocha jaayega. Dhanyavaad, namaste."),
        "kn": ("ಸರಿ, ಕರೆಯನ್ನು ನಿಲ್ಲಿಸಿದ್ದೇನೆ. ಇನ್ನೇನೂ ಕೇಳುವುದಿಲ್ಲ. ಧನ್ಯವಾದಗಳು.",
               "Sari, kareyannu nillisiddene. Innenoo keluvudilla. Dhanyavaadagalu."),
        "ta": ("சரி, அழைப்பை நிறுத்திவிட்டேன். இனி எதுவும் கேட்கப்படாது. நன்றி. வணக்கம்.",
               "Sari, azhaippai niruththivitten. Ini edhuvum ketkappadaadhu. Nandri. Vanakkam."),
        "te": ("సరే, కాల్ ఆపేశాను. ఇంకేమీ అడగను. ధన్యవాదాలు. నమస్కారం.",
               "Sare, call aapesaanu. Inkemee adaganu. Dhanyavaadaalu. Namaskaaram."),
    },
    "callback_ok": {
        "en": ("No problem. We will call you back later. Thank you. Goodbye.",) * 2,
        "hi": ("कोई बात नहीं। हम आपको बाद में फिर कॉल करेंगे। धन्यवाद, नमस्ते।",
               "Koi baat nahin. Hum aapko baad mein phir call karenge. Dhanyavaad, namaste."),
        "kn": ("ಪರವಾಗಿಲ್ಲ. ನಾವು ನಿಮಗೆ ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತೇವೆ. ಧನ್ಯವಾದಗಳು.",
               "Paravaagilla. Naavu nimage nantara matte kare maadutteve. Dhanyavaadagalu."),
        "ta": ("பரவாயில்லை. பிறகு உங்களை மீண்டும் அழைக்கிறோம். நன்றி. வணக்கம்.",
               "Paravaayillai. Piragu ungalai meendum azhaikkirom. Nandri. Vanakkam."),
        "te": ("పర్వాలేదు. తర్వాత మీకు మళ్ళీ కాల్ చేస్తాము. ధన్యవాదాలు. నమస్కారం.",
               "Parvaaledu. Tarvaata meeku malli call chestaamu. Dhanyavaadaalu. Namaskaaram."),
    },
    "slower_ok": {
        "en": ("Sure, I will speak more slowly.",) * 2,
        "hi": ("ज़रूर, मैं धीरे बोलूँगी।", "Zaroor, main dheere bolungi."),
        "kn": ("ಖಂಡಿತ, ನಾನು ನಿಧಾನವಾಗಿ ಮಾತನಾಡುತ್ತೇನೆ.", "Khanditha, naanu nidhaanavaagi maatanaaduttene."),
        "ta": ("நிச்சயமாக, நான் மெதுவாகப் பேசுகிறேன்.", "Nichchayamaaga, naan medhuvaaga pesugiren."),
        "te": ("తప్పకుండా, నేను నెమ్మదిగా మాట్లాడతాను.", "Tappakundaa, nenu nemmadigaa maatlaadataanu."),
    },
    "thanks": {
        "en": ("Thank you.",) * 2,
        "hi": ("धन्यवाद।", "Dhanyavaad."),
        "kn": ("ಧನ್ಯವಾದಗಳು.", "Dhanyavaadagalu."),
        "ta": ("நன்றி.", "Nandri."),
        "te": ("ధన్యవాదాలు.", "Dhanyavaadaalu."),
    },
    "dob_ask": {
        "en": ("To confirm it is you, please tell me your date of birth.",) * 2,
        "hi": ("पहचान के लिए कृपया अपनी जन्म तिथि बताइए।", "Pehchaan ke liye kripya apni janm tithi bataiye."),
        "kn": ("ನಿಮ್ಮ ಗುರುತಿಗಾಗಿ, ದಯವಿಟ್ಟು ನಿಮ್ಮ ಹುಟ್ಟಿದ ದಿನಾಂಕ ಹೇಳಿ.",
               "Nimma gurutigaagi, dayavittu nimma huttida dinaanka heli."),
        "ta": ("நீங்கள்தான் என்பதை உறுதிப்படுத்த, உங்கள் பிறந்த தேதியைச் சொல்லுங்கள்.",
               "Neengal thaan enbathai urudhippaduththa, ungal pirandha thethiyai sollungal."),
        "te": ("మీరేనని నిర్ధారించడానికి, దయచేసి మీ పుట్టిన తేదీ చెప్పండి.",
               "Meerenani nirdhaarinchadaaniki, dayachesi mee puttina tedee cheppandi."),
    },
    "dob_rephrase": {
        "en": ("Please say your date of birth like this: 15 March 1990.",) * 2,
        "hi": ("अपनी जन्म तिथि ऐसे बताइए: 15 मार्च 1990।", "Apni janm tithi aise bataiye: 15 March 1990."),
        "kn": ("ನಿಮ್ಮ ಹುಟ್ಟಿದ ದಿನಾಂಕವನ್ನು ಹೀಗೆ ಹೇಳಿ: 15 ಮಾರ್ಚ್ 1990.",
               "Nimma huttida dinaankavannu heege heli: 15 March 1990."),
        "ta": ("உங்கள் பிறந்த தேதியை இப்படிச் சொல்லுங்கள்: 15 மார்ச் 1990.",
               "Ungal pirandha thethiyai ippadi sollungal: 15 March 1990."),
        "te": ("మీ పుట్టిన తేదీని ఇలా చెప్పండి: 15 మార్చి 1990.", "Mee puttina tedeeni ilaa cheppandi: 15 March 1990."),
    },
    "dob_options": {
        "en": ("Please say only the numbers: day, then month, then year.",) * 2,
        "hi": ("कृपया सिर्फ़ अंक बोलिए: दिन, फिर महीना, फिर साल।", "Kripya sirf ank boliye: din, phir mahina, phir saal."),
        "kn": ("ದಯವಿಟ್ಟು ಸಂಖ್ಯೆಗಳನ್ನು ಮಾತ್ರ ಹೇಳಿ: ದಿನ, ತಿಂಗಳು, ನಂತರ ವರ್ಷ.",
               "Dayavittu sankhyegalannu maatra heli: dina, tingalu, nantara varsha."),
        "ta": ("எண்களை மட்டும் சொல்லுங்கள்: நாள், பிறகு மாதம், பிறகு வருடம்.",
               "Engalai mattum sollungal: naal, piragu maadham, piragu varudam."),
        "te": ("అంకెలు మాత్రమే చెప్పండి: రోజు, తర్వాత నెల, తర్వాత సంవత్సరం.",
               "Ankelu maatrame cheppandi: roju, tarvaata nela, tarvaata samvatsaram."),
    },
    "heard": {
        "en": ("I heard {value}.",) * 2,
        "hi": ("मैंने सुना {value}।", "Maine suna {value}."),
        "kn": ("ನಾನು ಕೇಳಿದ್ದು {value}.", "Naanu keliddu {value}."),
        "ta": ("நான் கேட்டது {value}.", "Naan kettadhu {value}."),
        "te": ("నేను విన్నది {value}.", "Nenu vinnadi {value}."),
    },
    "match": {
        "en": ("That matches our records.",) * 2,
        "hi": ("यह हमारे रिकॉर्ड से मेल खाता है।", "Yeh hamare record se mel khaata hai."),
        "kn": ("ಇದು ನಮ್ಮ ದಾಖಲೆಗೆ ಹೊಂದುತ್ತದೆ.", "Idu namma daakhalege honduttade."),
        "ta": ("இது எங்கள் பதிவுகளுடன் பொருந்துகிறது.", "Idhu engal pathivugaludan porundhugiradhu."),
        "te": ("ఇది మా రికార్డులతో సరిపోతుంది.", "Idi maa recordulato saripotundi."),
    },
    "no_match": {
        "en": ("That does not match our records.",) * 2,
        "hi": ("यह हमारे रिकॉर्ड से मेल नहीं खाता।", "Yeh hamare record se mel nahin khaata."),
        "kn": ("ಇದು ನಮ್ಮ ದಾಖಲೆಗೆ ಹೊಂದುತ್ತಿಲ್ಲ.", "Idu namma daakhalege honduttilla."),
        "ta": ("இது எங்கள் பதிவுகளுடன் பொருந்தவில்லை.", "Idhu engal pathivugaludan porundhavillai."),
        "te": ("ఇది మా రికార్డులతో సరిపోలడం లేదు.", "Idi maa recordulato saripoladam ledu."),
    },
    "pan_ask": {
        "en": ("Please tell me the last four digits of your PAN card.",) * 2,
        "hi": ("कृपया अपने PAN कार्ड के आख़िरी चार अंक बताइए।", "Kripya apne PAN card ke aakhri chaar ank bataiye."),
        "kn": ("ದಯವಿಟ್ಟು ನಿಮ್ಮ PAN ಕಾರ್ಡ್‌ನ ಕೊನೆಯ ನಾಲ್ಕು ಅಂಕೆಗಳನ್ನು ಹೇಳಿ.",
               "Dayavittu nimma PAN card na koneya naalku ankegalannu heli."),
        "ta": ("உங்கள் PAN கார்டின் கடைசி நான்கு இலக்கங்களைச் சொல்லுங்கள்.",
               "Ungal PAN cardin kadaisi naangu ilakkangalai sollungal."),
        "te": ("దయచేసి మీ PAN కార్డ్ చివరి నాలుగు అంకెలు చెప్పండి.", "Dayachesi mee PAN card chivari naalugu ankelu cheppandi."),
    },
    "pan_rephrase": {
        "en": ("Please say the four numbers of your PAN card, one by one.",) * 2,
        "hi": ("कृपया PAN कार्ड के चार अंक एक-एक करके बोलिए।", "Kripya PAN card ke chaar ank ek ek karke boliye."),
        "kn": ("ದಯವಿಟ್ಟು PAN ಕಾರ್ಡ್‌ನ ನಾಲ್ಕು ಅಂಕೆಗಳನ್ನು ಒಂದೊಂದಾಗಿ ಹೇಳಿ.",
               "Dayavittu PAN card na naalku ankegalannu ondondaagi heli."),
        "ta": ("PAN கார்டின் நான்கு இலக்கங்களை ஒவ்வொன்றாகச் சொல்லுங்கள்.",
               "PAN cardin naangu ilakkangalai ovvondraaga sollungal."),
        "te": ("PAN కార్డ్ నాలుగు అంకెలను ఒక్కొక్కటిగా చెప్పండి.", "PAN card naalugu ankelanu okkokkatigaa cheppandi."),
    },
    "pan_options": {
        "en": ("Say only four digits, for example: 1, 2, 3, 4.",) * 2,
        "hi": ("सिर्फ़ चार अंक बोलिए, जैसे: 1, 2, 3, 4।", "Sirf chaar ank boliye, jaise: 1, 2, 3, 4."),
        "kn": ("ನಾಲ್ಕು ಅಂಕೆಗಳನ್ನು ಮಾತ್ರ ಹೇಳಿ, ಉದಾಹರಣೆಗೆ: 1, 2, 3, 4.",
               "Naalku ankegalannu maatra heli, udaaharanege: 1, 2, 3, 4."),
        "ta": ("நான்கு இலக்கங்களை மட்டும் சொல்லுங்கள், உதாரணமாக: 1, 2, 3, 4.",
               "Naangu ilakkangalai mattum sollungal, udhaaranamaaga: 1, 2, 3, 4."),
        "te": ("నాలుగు అంకెలు మాత్రమే చెప్పండి, ఉదాహరణకు: 1, 2, 3, 4.",
               "Naalugu ankelu maatrame cheppandi, udaaharanaku: 1, 2, 3, 4."),
    },
    "otp_ask": {
        "en": ("I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. "
               "Please read the 4 digits to me.",) * 2,
        "hi": ("मैंने अभी आपके रजिस्टर्ड मोबाइल नंबर पर {business} का 4 अंकों का कॉल कोड SMS से भेजा है। कृपया वे 4 अंक मुझे पढ़कर सुनाइए।",
               "Maine abhi aapke registered mobile number par {business} ka 4 ankon ka call code SMS se bheja hai. Kripya ve 4 ank mujhe padhkar sunaiye."),
        "kn": ("ನಿಮ್ಮ ನೋಂದಾಯಿತ ಮೊಬೈಲ್ ಸಂಖ್ಯೆಗೆ {business} ನಿಂದ 4 ಅಂಕೆಯ ಕರೆ ಕೋಡ್ ಅನ್ನು SMS ಮೂಲಕ ಈಗ ಕಳುಹಿಸಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ಆ 4 ಅಂಕೆಗಳನ್ನು ಓದಿ ಹೇಳಿ.",
               "Nimma nondaayita mobile sankhyege {business} ninda 4 ankeya kare code annu SMS moolaka eega kaluhisiddene. Dayavittu aa 4 ankegalannu odi heli."),
        "ta": ("உங்கள் பதிவு செய்த மொபைல் எண்ணுக்கு {business} இலிருந்து 4 இலக்க அழைப்புக் குறியீட்டை SMS மூலம் இப்போது அனுப்பியுள்ளேன். அந்த 4 இலக்கங்களைப் படித்துச் சொல்லுங்கள்.",
               "Ungal pathivu seydha mobile ennukku {business} ilirundhu 4 ilakka azhaippu kuriyeettai SMS moolam ippodhu anuppiyullen. Andha 4 ilakkangalai padiththu sollungal."),
        "te": ("మీ నమోదు చేసిన మొబైల్ నంబర్‌కు {business} నుండి 4 అంకెల కాల్ కోడ్‌ను SMS ద్వారా ఇప్పుడే పంపాను. దయచేసి ఆ 4 అంకెలను చదివి చెప్పండి.",
               "Mee namodu chesina mobile number ku {business} nundi 4 ankela call code nu SMS dwaaraa ippude pampaanu. Dayachesi aa 4 ankelanu chadivi cheppandi."),
    },
    "otp_rephrase": {
        "en": ("Please open the SMS from {business} and read the 4 digits, one at a time.",) * 2,
        "hi": ("कृपया {business} का SMS खोलिए और 4 अंक एक-एक करके बोलिए।", "Kripya {business} ka SMS kholiye aur 4 ank ek ek karke boliye."),
        "kn": ("ದಯವಿಟ್ಟು {business} ನ SMS ತೆರೆದು 4 ಅಂಕೆಗಳನ್ನು ಒಂದೊಂದಾಗಿ ಹೇಳಿ.", "Dayavittu {business} na SMS teredu 4 ankegalannu ondondaagi heli."),
        "ta": ("{business} இன் SMS ஐத் திறந்து 4 இலக்கங்களை ஒவ்வொன்றாகச் சொல்லுங்கள்.",
               "{business} in SMS ai thirandhu 4 ilakkangalai ovvondraaga sollungal."),
        "te": ("దయచేసి {business} SMS తెరిచి 4 అంకెలను ఒక్కొక్కటిగా చెప్పండి.", "Dayachesi {business} SMS terichi 4 ankelanu okkokkatigaa cheppandi."),
    },
    "otp_ok": {
        "en": ("Thank you, the code matches.",) * 2,
        "hi": ("धन्यवाद, कोड सही है।", "Dhanyavaad, code sahi hai."),
        "kn": ("ಧನ್ಯವಾದಗಳು, ಕೋಡ್ ಹೊಂದುತ್ತದೆ.", "Dhanyavaadagalu, code honduttade."),
        "ta": ("நன்றி, குறியீடு பொருந்துகிறது.", "Nandri, kuriyeedu porundhugiradhu."),
        "te": ("ధన్యవాదాలు, కోడ్ సరిపోయింది.", "Dhanyavaadaalu, code saripoyindi."),
    },
    "otp_wrong": {
        "en": ("That code does not match.",) * 2,
        "hi": ("यह कोड मेल नहीं खाता।", "Yeh code mel nahin khaata."),
        "kn": ("ಆ ಕೋಡ್ ಹೊಂದುತ್ತಿಲ್ಲ.", "Aa code honduttilla."),
        "ta": ("அந்தக் குறியீடு பொருந்தவில்லை.", "Andha kuriyeedu porundhavillai."),
        "te": ("ఆ కోడ్ సరిపోలేదు.", "Aa code saripoledu."),
    },
    "otp_unavailable": {
        "en": ("We could not send the SMS code right now, so a staff member will double-check this call.",) * 2,
        "hi": ("हम अभी SMS कोड नहीं भेज पाए, इसलिए एक कर्मचारी इस कॉल की दोबारा जाँच करेंगे।",
               "Hum abhi SMS code nahin bhej paaye, isliye ek karmachaari is call ki dobara jaanch karenge."),
        "kn": ("ಈಗ SMS ಕೋಡ್ ಕಳುಹಿಸಲು ಆಗಲಿಲ್ಲ, ಆದ್ದರಿಂದ ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ಈ ಕರೆಯನ್ನು ಮತ್ತೊಮ್ಮೆ ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
               "Eega SMS code kaluhisalu aagalilla, aaddarinda sibbandiyobbaru ee kareyannu mattomme parisheelisuttaare."),
        "ta": ("இப்போது SMS குறியீட்டை அனுப்ப முடியவில்லை, எனவே ஊழியர் ஒருவர் இந்த அழைப்பை மீண்டும் சரிபார்ப்பார்.",
               "Ippodhu SMS kuriyeettai anuppa mudiyavillai, enave oozhiyar oruvar indha azhaippai meendum saripaarppaar."),
        "te": ("ఇప్పుడు SMS కోడ్ పంపలేకపోయాము, కాబట్టి సిబ్బంది ఒకరు ఈ కాల్‌ను మళ్ళీ పరిశీలిస్తారు.",
               "Ippudu SMS code pampalekapoyaamu, kaabatti sibbandi okaru ee call nu malli pariseelistaaru."),
    },
    "verify_failed": {
        "en": ("Sorry, I could not verify your identity. A staff member from {business} will call you back. Goodbye.",) * 2,
        "hi": ("माफ़ कीजिए, हम आपकी पहचान की पुष्टि नहीं कर पाए। {business} से एक कर्मचारी आपको वापस कॉल करेंगे। नमस्ते।",
               "Maaf kijiye, hum aapki pehchaan ki pushti nahin kar paaye. {business} se ek karmachaari aapko wapas call karenge. Namaste."),
        "kn": ("ಕ್ಷಮಿಸಿ, ನಿಮ್ಮ ಗುರುತನ್ನು ದೃಢೀಕರಿಸಲು ಆಗಲಿಲ್ಲ. {business} ನಿಂದ ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ನಿಮಗೆ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
               "Kshamisi, nimma gurutannu dhrudheekarisalu aagalilla. {business} ninda sibbandiyobbaru nimage matte kare maaduttaare."),
        "ta": ("மன்னிக்கவும், உங்கள் அடையாளத்தை உறுதிப்படுத்த முடியவில்லை. {business} ஊழியர் ஒருவர் உங்களை மீண்டும் அழைப்பார். வணக்கம்.",
               "Mannikkavum, ungal adaiyaalaththai urudhippaduththa mudiyavillai. {business} oozhiyar oruvar ungalai meendum azhaippaar. Vanakkam."),
        "te": ("క్షమించండి, మీ గుర్తింపును నిర్ధారించలేకపోయాము. {business} నుండి సిబ్బంది ఒకరు మీకు మళ్ళీ కాల్ చేస్తారు. నమస్కారం.",
               "Kshaminchandi, mee gurtimpunu nirdhaarinchalekapoyaamu. {business} nundi sibbandi okaru meeku malli call chestaaru. Namaskaaram."),
    },
    "confirm_name": {
        "en": ("Your name in our records is {value}. Is this correct?",) * 2,
        "hi": ("हमारे रिकॉर्ड में आपका नाम {value} है। क्या यह सही है?", "Hamare record mein aapka naam {value} hai. Kya yeh sahi hai?"),
        "kn": ("ನಮ್ಮ ದಾಖಲೆಯಲ್ಲಿ ನಿಮ್ಮ ಹೆಸರು {value}. ಇದು ಸರಿಯೇ?", "Namma daakhaleyalli nimma hesaru {value}. Idu sariye?"),
        "ta": ("எங்கள் பதிவில் உங்கள் பெயர் {value}. இது சரியா?", "Engal pathivil ungal peyar {value}. Idhu sariyaa?"),
        "te": ("మా రికార్డులో మీ పేరు {value}. ఇది సరైనదేనా?", "Maa recordulo mee peru {value}. Idi sarainadenaa?"),
    },
    "confirm_address": {
        "en": ("Your address in our records is {value}. Is this correct?",) * 2,
        "hi": ("हमारे रिकॉर्ड में आपका पता {value} है। क्या यह सही है?", "Hamare record mein aapka pata {value} hai. Kya yeh sahi hai?"),
        "kn": ("ನಮ್ಮ ದಾಖಲೆಯಲ್ಲಿ ನಿಮ್ಮ ವಿಳಾಸ {value}. ಇದು ಸರಿಯೇ?", "Namma daakhaleyalli nimma vilaasa {value}. Idu sariye?"),
        "ta": ("எங்கள் பதிவில் உங்கள் முகவரி {value}. இது சரியா?", "Engal pathivil ungal mugavari {value}. Idhu sariyaa?"),
        "te": ("మా రికార్డులో మీ చిరునామా {value}. ఇది సరైనదేనా?", "Maa recordulo mee chirunaamaa {value}. Idi sarainadenaa?"),
    },
    "ask_correct_name": {
        "en": ("Okay. Please tell me your correct name.",) * 2,
        "hi": ("ठीक है। कृपया अपना सही नाम बताइए।", "Theek hai. Kripya apna sahi naam bataiye."),
        "kn": ("ಸರಿ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸರಿಯಾದ ಹೆಸರು ಹೇಳಿ.", "Sari. Dayavittu nimma sariyaada hesaru heli."),
        "ta": ("சரி. உங்கள் சரியான பெயரைச் சொல்லுங்கள்.", "Sari. Ungal sariyaana peyarai sollungal."),
        "te": ("సరే. దయచేసి మీ సరైన పేరు చెప్పండి.", "Sare. Dayachesi mee saraina peru cheppandi."),
    },
    "ask_correct_address": {
        "en": ("Okay. Please tell me your correct address.",) * 2,
        "hi": ("ठीक है। कृपया अपना सही पता बताइए।", "Theek hai. Kripya apna sahi pata bataiye."),
        "kn": ("ಸರಿ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸರಿಯಾದ ವಿಳಾಸ ಹೇಳಿ.", "Sari. Dayavittu nimma sariyaada vilaasa heli."),
        "ta": ("சரி. உங்கள் சரியான முகவரியைச் சொல்லுங்கள்.", "Sari. Ungal sariyaana mugavariyai sollungal."),
        "te": ("సరే. దయచేసి మీ సరైన చిరునామా చెప్పండి.", "Sare. Dayachesi mee saraina chirunaamaa cheppandi."),
    },
    "correction_repeat": {
        "en": ("I heard: {value}. Is that correct?",) * 2,
        "hi": ("मैंने सुना: {value}। क्या यह सही है?", "Maine suna: {value}. Kya yeh sahi hai?"),
        "kn": ("ನಾನು ಕೇಳಿದ್ದು: {value}. ಇದು ಸರಿಯೇ?", "Naanu keliddu: {value}. Idu sariye?"),
        "ta": ("நான் கேட்டது: {value}. இது சரியா?", "Naan kettadhu: {value}. Idhu sariyaa?"),
        "te": ("నేను విన్నది: {value}. ఇది సరైనదేనా?", "Nenu vinnadi: {value}. Idi sarainadenaa?"),
    },
    "correction_saved": {
        "en": ("Thank you, I have noted this for our staff to update.",) * 2,
        "hi": ("धन्यवाद, मैंने यह बदलाव हमारे स्टाफ़ के लिए नोट कर लिया है।",
               "Dhanyavaad, maine yeh badlaav hamare staff ke liye note kar liya hai."),
        "kn": ("ಧನ್ಯವಾದಗಳು, ಈ ಬದಲಾವಣೆಯನ್ನು ನಮ್ಮ ಸಿಬ್ಬಂದಿಗಾಗಿ ಗುರುತು ಮಾಡಿಕೊಂಡಿದ್ದೇನೆ.",
               "Dhanyavaadagalu, ee badalaavaneyannu namma sibbandigaagi gurutu maadikondiddene."),
        "ta": ("நன்றி, இந்த மாற்றத்தை எங்கள் ஊழியர்கள் புதுப்பிக்கக் குறித்துக்கொண்டேன்.",
               "Nandri, indha maatraththai engal oozhiyargal pudhuppikka kuriththukkonden."),
        "te": ("ధన్యవాదాలు, ఈ మార్పును మా సిబ్బంది నవీకరించడానికి నమోదు చేసుకున్నాను.",
               "Dhanyavaadaalu, ee maarpunu maa sibbandi naveekarinchadaaniki namodu chesukunnaanu."),
    },
    "closing_ok": {
        "en": ("All your details are confirmed. Thank you, {name}. Have a good day. Goodbye.",) * 2,
        "hi": ("आपकी सारी जानकारी की पुष्टि हो गई है। धन्यवाद {name} जी, आपका दिन शुभ हो। नमस्ते।",
               "Aapki saari jaankari ki pushti ho gayi hai. Dhanyavaad {name} ji, aapka din shubh ho. Namaste."),
        "kn": ("ನಿಮ್ಮ ಎಲ್ಲಾ ವಿವರಗಳು ದೃಢೀಕರಿಸಲ್ಪಟ್ಟಿವೆ. ಧನ್ಯವಾದಗಳು {name} ಅವರೇ. ಶುಭ ದಿನ.",
               "Nimma ella vivaragalu dhrudheekarisalpattive. Dhanyavaadagalu {name} avare. Shubha dina."),
        "ta": ("உங்கள் விவரங்கள் அனைத்தும் உறுதிப்படுத்தப்பட்டன. நன்றி {name} அவர்களே. நல்ல நாளாக அமையட்டும். வணக்கம்.",
               "Ungal vivarangal anaiththum urudhippaduththappattana. Nandri {name} avargale. Nalla naalaaga amaiyattum. Vanakkam."),
        "te": ("మీ వివరాలన్నీ నిర్ధారించబడ్డాయి. ధన్యవాదాలు {name} గారు. శుభదినం. నమస్కారం.",
               "Mee vivaraalannee nirdhaarinchabaddaayi. Dhanyavaadaalu {name} gaaru. Shubhadinam. Namaskaaram."),
    },
    "closing_corrections": {
        "en": ("Thank you, {name}. Your details are confirmed, and our staff will check your correction. Goodbye.",) * 2,
        "hi": ("धन्यवाद {name} जी। आपकी जानकारी की पुष्टि हो गई है और आपका बदलाव हमारा स्टाफ़ जाँचेगा। नमस्ते।",
               "Dhanyavaad {name} ji. Aapki jaankari ki pushti ho gayi hai aur aapka badlaav hamara staff jaanchega. Namaste."),
        "kn": ("ಧನ್ಯವಾದಗಳು {name} ಅವರೇ. ನಿಮ್ಮ ವಿವರಗಳು ದೃಢೀಕರಿಸಲ್ಪಟ್ಟಿವೆ, ನಿಮ್ಮ ಬದಲಾವಣೆಯನ್ನು ನಮ್ಮ ಸಿಬ್ಬಂದಿ ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
               "Dhanyavaadagalu {name} avare. Nimma vivaragalu dhrudheekarisalpattive, nimma badalaavaneyannu namma sibbandi parisheelisuttaare."),
        "ta": ("நன்றி {name} அவர்களே. உங்கள் விவரங்கள் உறுதிப்படுத்தப்பட்டன, உங்கள் திருத்தத்தை எங்கள் ஊழியர்கள் சரிபார்ப்பார்கள். வணக்கம்.",
               "Nandri {name} avargale. Ungal vivarangal urudhippaduththappattana, ungal thiruththaththai engal oozhiyargal saripaarppaargal. Vanakkam."),
        "te": ("ధన్యవాదాలు {name} గారు. మీ వివరాలు నిర్ధారించబడ్డాయి, మీ సవరణను మా సిబ్బంది పరిశీలిస్తారు. నమస్కారం.",
               "Dhanyavaadaalu {name} gaaru. Mee vivaraalu nirdhaarinchabaddaayi, mee savarananu maa sibbandi pariseelistaaru. Namaskaaram."),
    },
    "handoff": {
        "en": ("Sure. I will ask a staff member from {business} to call you. Thank you. Goodbye.",) * 2,
        "hi": ("ज़रूर। मैं {business} के एक कर्मचारी को आपको कॉल करने के लिए कहूँगी। धन्यवाद, नमस्ते।",
               "Zaroor. Main {business} ke ek karmachaari ko aapko call karne ke liye kahungi. Dhanyavaad, namaste."),
        "kn": ("ಖಂಡಿತ. {business} ನ ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ. ಧನ್ಯವಾದಗಳು.",
               "Khanditha. {business} na sibbandiyobbaru nimage kare maaduttaare. Dhanyavaadagalu."),
        "ta": ("நிச்சயமாக. {business} ஊழியர் ஒருவர் உங்களை அழைப்பார். நன்றி. வணக்கம்.",
               "Nichchayamaaga. {business} oozhiyar oruvar ungalai azhaippaar. Nandri. Vanakkam."),
        "te": ("తప్పకుండా. {business} సిబ్బంది ఒకరు మీకు కాల్ చేస్తారు. ధన్యవాదాలు. నమస్కారం.",
               "Tappakundaa. {business} sibbandi okaru meeku call chestaaru. Dhanyavaadaalu. Namaskaaram."),
    },
    "too_many": {
        "en": ("Sorry, I am having trouble understanding. A staff member will call you back. Goodbye.",) * 2,
        "hi": ("माफ़ कीजिए, मुझे समझने में दिक्कत हो रही है। एक कर्मचारी आपको वापस कॉल करेंगे। नमस्ते।",
               "Maaf kijiye, mujhe samajhne mein dikkat ho rahi hai. Ek karmachaari aapko wapas call karenge. Namaste."),
        "kn": ("ಕ್ಷಮಿಸಿ, ನನಗೆ ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲು ಕಷ್ಟವಾಗುತ್ತಿದೆ. ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ನಿಮಗೆ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
               "Kshamisi, nanage arthamaadikollalu kashtavaaguttide. Sibbandiyobbaru nimage matte kare maaduttaare."),
        "ta": ("மன்னிக்கவும், எனக்குப் புரிந்துகொள்வதில் சிரமம் உள்ளது. ஊழியர் ஒருவர் உங்களை மீண்டும் அழைப்பார். வணக்கம்.",
               "Mannikkavum, enakku purindhukolvadhil siramam ulladhu. Oozhiyar oruvar ungalai meendum azhaippaar. Vanakkam."),
        "te": ("క్షమించండి, నాకు అర్థం చేసుకోవడంలో ఇబ్బందిగా ఉంది. సిబ్బంది ఒకరు మీకు మళ్ళీ కాల్ చేస్తారు. నమస్కారం.",
               "Kshaminchandi, naaku artham chesukovadamlo ibbandigaa undi. Sibbandi okaru meeku malli call chestaaru. Namaskaaram."),
    },
    "sorry_hear": {
        "en": ("Sorry, I couldn't hear you. Could you say that again?",) * 2,
        "hi": ("माफ़ कीजिए, आपकी आवाज़ नहीं आई। क्या आप फिर से बोल सकते हैं?",
               "Maaf kijiye, aapki awaaz nahin aayi. Kya aap phir se bol sakte hain?"),
        "kn": ("ಕ್ಷಮಿಸಿ, ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೊಮ್ಮೆ ಹೇಳುತ್ತೀರಾ?",
               "Kshamisi, nimma dhwani kelisalilla. Dayavittu mattomme helutteera?"),
        "ta": ("மன்னிக்கவும், உங்கள் குரல் கேட்கவில்லை. மீண்டும் சொல்ல முடியுமா?",
               "Mannikkavum, ungal kural ketkavillai. Meendum solla mudiyumaa?"),
        "te": ("క్షమించండి, మీ గొంతు వినిపించలేదు. మళ్ళీ చెప్పగలరా?", "Kshaminchandi, mee gontu vinipinchaledu. Malli cheppagalaraa?"),
    },
    "no_answer_end": {
        "en": ("I still can't hear you. We will call you again later. Goodbye.",) * 2,
        "hi": ("अभी भी आवाज़ नहीं आ रही। हम आपको बाद में फिर कॉल करेंगे। नमस्ते।",
               "Abhi bhi awaaz nahin aa rahi. Hum aapko baad mein phir call karenge. Namaste."),
        "kn": ("ಇನ್ನೂ ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳಿಸುತ್ತಿಲ್ಲ. ನಾವು ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತೇವೆ.",
               "Innoo nimma dhwani kelisuttilla. Naavu nantara matte kare maadutteve."),
        "ta": ("இன்னும் உங்கள் குரல் கேட்கவில்லை. பிறகு மீண்டும் அழைக்கிறோம். வணக்கம்.",
               "Innum ungal kural ketkavillai. Piragu meendum azhaikkirom. Vanakkam."),
        "te": ("ఇంకా మీ గొంతు వినిపించడం లేదు. తర్వాత మళ్ళీ కాల్ చేస్తాము. నమస్కారం.",
               "Inkaa mee gontu vinipinchadam ledu. Tarvaata malli call chestaamu. Namaskaaram."),
    },
    "unclear": {
        "en": ("Sorry, I didn't understand.",) * 2,
        "hi": ("माफ़ कीजिए, मैं समझ नहीं पाई।", "Maaf kijiye, main samajh nahin paayi."),
        "kn": ("ಕ್ಷಮಿಸಿ, ನನಗೆ ಅರ್ಥವಾಗಲಿಲ್ಲ.", "Kshamisi, nanage arthavaagalilla."),
        "ta": ("மன்னிக்கவும், எனக்குப் புரியவில்லை.", "Mannikkavum, enakku puriyavillai."),
        "te": ("క్షమించండి, నాకు అర్థం కాలేదు.", "Kshaminchandi, naaku artham kaaledu."),
    },
    "lang_switched": {
        "en": ("Sure, let's continue in English.",) * 2,
        "hi": ("ठीक है, हिंदी में बात करते हैं।", "Theek hai, Hindi mein baat karte hain."),
        "kn": ("ಸರಿ, ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡೋಣ.", "Sari, Kannadadalli maatanaadona."),
        "ta": ("சரி, தமிழில் பேசலாம்.", "Sari, Thamizhil pesalaam."),
        "te": ("సరే, తెలుగులో మాట్లాడదాం.", "Sare, Telugulo maatlaadadaam."),
    },
}

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई",
           "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "kn": ["ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ",
           "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"],
    "ta": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை",
           "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
    "te": ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై",
           "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"],
}


def line(key: str, lang: str, **kw) -> dict:
    """Return {'text', 'roman', 'en'} for one prompt key, with values filled in.

    `value` may be a dict {lang: str, 'roman': str} for language-aware values
    such as dates; plain strings are used as-is.
    """
    lang = lang if lang in LANGS else "en"
    native, roman = P[key][lang]
    en = P[key]["en"][0]
    v = kw.pop("value", "")
    kw.setdefault("retention", 180)
    kw.setdefault("grievance", "the number in our SMS")
    if isinstance(v, dict):
        v_native, v_roman, v_en = v.get(lang, v["en"]), v.get("roman", v["en"]), v["en"]
    else:
        v_native = v_roman = v_en = v
    return {
        "text": native.format(value=v_native, **kw),
        "roman": roman.format(value=v_roman, **kw),
        "en": en.format(value=v_en, **kw),
    }


def join(*parts: dict) -> dict:
    """Concatenate several `line()` results into one utterance."""
    return {k: " ".join(p[k] for p in parts) for k in ("text", "roman", "en")}


def format_date(day: int, month: int, year: int) -> dict:
    """Language-aware spoken date, e.g. {'en': '15 March 1990', 'kn': '15 ಮಾರ್ಚ್ 1990'}."""
    out = {lang: f"{day} {MONTHS[lang][month - 1]} {year}" for lang in LANGS}
    out["roman"] = out["en"]
    return out


def review_sheet() -> list[dict]:
    """Every line in every language, safety lines first, for native-speaker sign-off."""
    keys = list(SAFETY_KEYS) + [k for k in P if k not in SAFETY_KEYS]
    rows = []
    for k in keys:
        for lang in LANGS:
            native, roman = P[k][lang]
            rows.append({"key": k, "lang": lang, "safety": k in SAFETY_KEYS, "native": native,
                         "roman": roman, "english": P[k]["en"][0], "status": REVIEW[lang]})
    return rows
