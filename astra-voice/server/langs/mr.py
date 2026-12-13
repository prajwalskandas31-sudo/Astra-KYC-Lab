"""Marathi (मराठी). Devanagari, like Hindi: see SCOPED and WORDS['devanagari_markers']."""

from ._table import number_table

CODE, NAME, NATIVE_NAME, SCRIPT = "mr", "Marathi", "मराठी", "Devanagari"
LOCALE = SARVAM_CODE = "mr-IN"
REVIEW = "draft, pending native-speaker review (new)"

MONTHS = ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै",
          "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"]

LINES = {
    "greeting": ("नमस्कार {name} जी, मी {business} कडून Astra बोलत आहे.",
                 "Namaskar {name} ji, mi {business} kadun Astra bolat aahe."),
    "safety_notice": ("तुमच्या सुरक्षिततेसाठी: आम्ही तुमच्याकडे कधीही बँक OTP, PIN, पासवर्ड किंवा पूर्ण कार्ड नंबर मागणार नाही. "
                      "आम्ही फक्त या कॉलदरम्यान पाठवलेला {business} कॉल कोड विचारू. "
                      "तुम्ही कधीही कॉल कट करून आमच्या SMS मधील नंबरवर परत कॉल करू शकता, किंवा एखाद्या व्यक्तीशी बोलायला सांगू शकता.",
                      "Tumchya surakshitatesathi: aamhi tumchyakade kadhihi bank OTP, PIN, password kinva poorna card number magnar nahi. "
                      "Aamhi fakt ya call-darmyan pathavlela {business} call code vicharu. "
                      "Tumhi kadhihi call cut karun aamchya SMS madhil numberavar parat call karu shakta, kinva ekhadya vyaktishi bolayla sangu shakta."),
    "privacy_notice": ("हा कॉल रेकॉर्ड केला जात आहे. उद्देश: {business} साठी तुमच्या KYC तपशिलांची पुष्टी करणे. "
                       "आम्ही रेकॉर्डिंग {retention} दिवस ठेवतो आणि नंतर ती हटवतो. "
                       "तक्रारीसाठी आमच्या तक्रार अधिकाऱ्यांशी {grievance} वर संपर्क साधा. "
                       "तुम्ही कधीही 'बंद करा' म्हणून कॉल थांबवू शकता. तुम्ही 'हळू बोला' किंवा 'नंतर कॉल करा' असेही म्हणू शकता.",
                       "Ha call record kela jaat aahe. Uddesh: {business} sathi tumchya KYC tapshilanchi pushti karne. "
                       "Aamhi recording {retention} divas thevto aani nantar ti hatavto. "
                       "Takrarisathi aamchya takrar adhikaryanshi {grievance} var sampark sadha. "
                       "Tumhi kadhihi 'band kara' mhanun call thambavu shakta. Tumhi 'halu bola' kinva 'nantar call kara' asehi mhanu shakta."),
    "consent_ask": ("रेकॉर्ड होत असलेला हा कॉल पुढे सुरू ठेवायला तुमची संमती आहे का? कृपया हो किंवा नाही सांगा.",
                    "Record hot asalela ha call pudhe suru thevayla tumchi sammati aahe ka? Krupaya ho kinva nahi sanga."),
    "helper_ask": ("कोणी तुम्हाला मदत करत असेल, तर आम्ही ते तुमच्या रेकॉर्डमध्ये नोंदवतो. या कॉलवर कुटुंबातील कोणी तुम्हाला मदत करत आहे का?",
                   "Koni tumhala madat karat asel, tar aamhi te tumchya recordmadhye nondavto. Ya callvar kutumbatil koni tumhala madat karat aahe ka?"),
    "helper_noted": ("धन्यवाद. मदत करणारी व्यक्ती कॉलवर राहू शकते, पण उत्तरे {name} यांनीच द्यायला हवीत. "
                     "आम्ही {name} यांच्या नोंदणीकृत फोनवर एक कोडही पाठवू.",
                     "Dhanyavaad. Madat karnari vyakti callvar rahu shakte, pan uttare {name} yaninch dyayla havit. "
                     "Aamhi {name} yanchya nondanikrut phonevar ek codehi pathavu."),
    "progress_start": ("आता काही छोट्या तपासण्या, सुमारे दोन मिनिटे लागतील.", "Aata kahi chhotya tapasnya, sumare don minite lagtil."),
    "last_one": ("शेवटचा प्रश्न.", "Shevatcha prashna."),
    "yesno_only": ("कृपया फक्त हो किंवा नाही सांगा.", "Krupaya fakt ho kinva nahi sanga."),
    "refused": ("काही हरकत नाही, आम्ही पुढे जाणार नाही. तुमच्या वेळेबद्दल धन्यवाद. नमस्कार.",
                "Kahi harkat nahi, aamhi pudhe janar nahi. Tumchya velebaddal dhanyavaad. Namaskar."),
    "stopped": ("ठीक आहे, मी कॉल थांबवला आहे. आता काहीही विचारले जाणार नाही. धन्यवाद. नमस्कार.",
                "Theek aahe, mi call thambavla aahe. Aata kahihi vicharle janar nahi. Dhanyavaad. Namaskar."),
    "callback_ok": ("काही हरकत नाही. आम्ही तुम्हाला नंतर परत कॉल करू. धन्यवाद. नमस्कार.",
                    "Kahi harkat nahi. Aamhi tumhala nantar parat call karu. Dhanyavaad. Namaskar."),
    "slower_ok": ("नक्की, मी हळू बोलते.", "Nakki, mi halu bolte."),
    "thanks": ("धन्यवाद.", "Dhanyavaad."),
    "astra_id_notice": ("गरज पडल्यास, आम्ही तुमचा 4 अंकी Astra ID देखील विचारू शकतो. तो तुमच्या शाखेने तुम्हाला प्रत्यक्ष, चिठ्ठीवर किंवा पासबुकच्या शिक्क्यावर दिला आहे. आम्ही तो कधीही SMS ने पाठवत नाही, आणि तो बँक OTP नाही.", "Garaj padlyas, aamhi tumcha 4 anki Astra ID dekhil vicharu shakto. To tumchya shakhene tumhala pratyaksha, chitthivar kinva passbookchya shikkyavar dila aahe. Aamhi to kadhihi SMS ne pathvat nahi, aani to bank OTP nahi."),
    "astra_id_ask": ("कृपया तुमचा 4 अंकी Astra ID सांगा. तो तुमच्या शाखेच्या चिठ्ठीवर किंवा पासबुकच्या शिक्क्यावर आहे.", "Krupaya tumcha 4 anki Astra ID sanga. To tumchya shakhechya chitthivar kinva passbookchya shikkyavar aahe."),
    "astra_id_ask_extra": ("अधिक सुरक्षिततेसाठी, कृपया तुमच्या शाखेच्या चिठ्ठीवरील 4 अंकी Astra ID देखील सांगा.", "Adhik surakshitatesathi, krupaya tumchya shakhechya chitthivaril 4 anki Astra ID dekhil sanga."),
    "astra_id_rephrase": ("कृपया तुमच्या Astra ID चे 4 अंक एकेक करून सांगा.", "Krupaya tumchya Astra ID che 4 anka ekek karun sanga."),
    "astra_id_wrong": ("हा Astra ID आमच्या नोंदींशी जुळत नाही. कृपया चिठ्ठी पाहून पुन्हा एकदा सांगा.", "Ha Astra ID aamchya nondinshi julat nahi. Krupaya chitthi pahun punha ekda sanga."),
    "astra_id_ok": ("धन्यवाद, तुमचा Astra ID जुळतो.", "Dhanyavaad, tumcha Astra ID julto."),
    "astra_id_none": ("काही हरकत नाही.", "Kahi harkat nahi."),
    "dob_ask": ("तुमची ओळख पटवण्यासाठी, कृपया तुमची जन्मतारीख सांगा. उदाहरणार्थ: 03 जून 2000.",
                "Tumchi olakh patavnyasathi, krupaya tumchi janmatarikh sanga. Udaharanarth: 03 June 2000."),
    "dob_rephrase": ("तुमची जन्मतारीख अशी सांगा: 03 जून 2000.", "Tumchi janmatarikh ashi sanga: 03 June 2000."),
    "dob_options": ("फक्त आकडे सांगा: आधी दिवस, मग महिना, मग वर्ष.", "Fakt aakde sanga: aadhi divas, mag mahina, mag varsha."),
    "heard": ("मी ऐकले: {value}.", "Mi aikle: {value}."),
    "match": ("हे आमच्या नोंदींशी जुळते.", "He aamchya nondinshi julte."),
    "no_match": ("हे आमच्या नोंदींशी जुळत नाही.", "He aamchya nondinshi julat nahi."),
    "pan_ask": ("कृपया तुमच्या PAN कार्डचे शेवटचे चार अंक सांगा.", "Krupaya tumchya PAN cardche shevatche chaar ank sanga."),
    "pan_rephrase": ("कृपया PAN कार्डचे चार अंक एकेक करून सांगा.", "Krupaya PAN cardche chaar ank ekek karun sanga."),
    "pan_options": ("फक्त चार अंक सांगा, उदाहरणार्थ: 1, 2, 3, 4.", "Fakt chaar ank sanga, udaharanarth: 1, 2, 3, 4."),
    "otp_ask": ("मी आत्ताच तुमच्या नोंदणीकृत मोबाइल नंबरवर {business} कडून 4 अंकी कॉल कोड असलेला SMS पाठवला आहे. "
                "कृपया ते 4 अंक मला वाचून दाखवा.",
                "Mi aattach tumchya nondanikrut mobile numberavar {business} kadun 4 anki call code asalela SMS pathavla aahe. "
                "Krupaya te 4 ank mala vachun dakhva."),
    "otp_rephrase": ("कृपया {business} चा SMS उघडा आणि 4 अंक एकेक करून वाचा.",
                     "Krupaya {business} cha SMS ughda aani 4 ank ekek karun vacha."),
    "otp_ok": ("धन्यवाद, कोड जुळला.", "Dhanyavaad, code julla."),
    "otp_wrong": ("तो कोड जुळत नाही.", "To code julat nahi."),
    "otp_unavailable": ("आत्ता SMS कोड पाठवता आला नाही, म्हणून आमचे कर्मचारी या कॉलची पुन्हा तपासणी करतील.",
                        "Aatta SMS code pathavta aala nahi, mhanun aamche karmachari ya callchi punha tapasni kartil."),
    "verify_failed": ("माफ करा, मी तुमची ओळख पटवू शकले नाही. {business} चे कर्मचारी तुम्हाला परत कॉल करतील. नमस्कार.",
                      "Maaf kara, mi tumchi olakh patavu shakle nahi. {business} che karmachari tumhala parat call kartil. Namaskar."),
    "confirm_name": ("आमच्या नोंदीमध्ये तुमचे नाव {value} आहे. हे बरोबर आहे का?",
                     "Aamchya nondimadhye tumche naav {value} aahe. He barobar aahe ka?"),
    "confirm_address": ("आमच्या नोंदीमध्ये तुमचा पत्ता {value} आहे. हे बरोबर आहे का?",
                        "Aamchya nondimadhye tumcha patta {value} aahe. He barobar aahe ka?"),
    "ask_correct_name": ("ठीक आहे. कृपया तुमचे बरोबर नाव सांगा.", "Theek aahe. Krupaya tumche barobar naav sanga."),
    "ask_correct_address": ("ठीक आहे. कृपया तुमचा बरोबर पत्ता सांगा.", "Theek aahe. Krupaya tumcha barobar patta sanga."),
    "correction_repeat": ("मी ऐकले: {value}. हे बरोबर आहे का?", "Mi aikle: {value}. He barobar aahe ka?"),
    "correction_saved": ("धन्यवाद, आमच्या कर्मचाऱ्यांनी अपडेट करावे म्हणून मी हे नोंदवले आहे.",
                         "Dhanyavaad, aamchya karmacharyanni update karave mhanun mi he nondavle aahe."),
    "closing_ok": ("तुमचे सर्व तपशील निश्चित झाले आहेत. धन्यवाद, {name} जी. तुमचा दिवस चांगला जावो. नमस्कार.",
                   "Tumche sarva tapshil nishchit jhale aahet. Dhanyavaad, {name} ji. Tumcha divas changla javo. Namaskar."),
    "closing_corrections": ("धन्यवाद, {name} जी. तुमचे तपशील निश्चित झाले आहेत, आणि आमचे कर्मचारी तुमची दुरुस्ती तपासतील. नमस्कार.",
                            "Dhanyavaad, {name} ji. Tumche tapshil nishchit jhale aahet, aani aamche karmachari tumchi durusti tapastil. Namaskar."),
    "handoff": ("नक्की. मी {business} च्या कर्मचाऱ्यांना तुम्हाला कॉल करायला सांगते. धन्यवाद. नमस्कार.",
                "Nakki. Mi {business} chya karmacharyanna tumhala call karayla sangte. Dhanyavaad. Namaskar."),
    "too_many": ("माफ करा, मला समजायला अडचण येत आहे. आमचे कर्मचारी तुम्हाला परत कॉल करतील. नमस्कार.",
                 "Maaf kara, mala samjayla adchan yet aahe. Aamche karmachari tumhala parat call kartil. Namaskar."),
    "sorry_hear": ("माफ करा, मला तुमचा आवाज ऐकू आला नाही. पुन्हा सांगाल का?",
                   "Maaf kara, mala tumcha aavaaj aiku aala nahi. Punha sangal ka?"),
    "no_answer_end": ("अजूनही तुमचा आवाज ऐकू येत नाही. आम्ही नंतर पुन्हा कॉल करू. नमस्कार.",
                      "Ajunhi tumcha aavaaj aiku yet nahi. Aamhi nantar punha call karu. Namaskar."),
    "unclear": ("माफ करा, मला समजले नाही.", "Maaf kara, mala samajle nahi."),
    "lang_offer": ("दुसऱ्या भाषेत बोलायचे असल्यास, फक्त त्या भाषेचे नाव सांगा.", "Dusrya bhashet bolayche aslyas, phakt tya bhasheche naav sanga."),
    "lang_switched": ("नक्की, आपण मराठीत बोलूया.", "Nakki, aapan Marathit boluya."),
    "resume_bridge": ("मी जिथे थांबले होते तिथून पुढे:", "Mi jithe thambale hote tithun pudhe:"),
    "continue_check": ("आपण पुढे जाऊया का?", "Aapan pudhe jauya ka?"),
    "finish_notice_first": ("एक क्षण, आधी मला सूचना पूर्ण करू द्या.", "Ek kshan, aadhi mala suchana poorna karu dya."),
    "side_future_call": ("हो, तुम्हाला हवे असल्यास आम्ही पुन्हा कॉल करू शकतो. तुम्ही कधीही 'नंतर कॉल करा' असे म्हणू शकता.",
                         "Ho, tumhala have asalyas aamhi punha call karu shakto. Tumhi kadhihi 'nantar call kara' ase mhanu shakta."),
    "side_purpose": ("हा कॉल फक्त {business} साठी तुमच्या KYC तपशिलांची पुष्टी करण्यासाठी आहे. "
                     "आम्ही तुमचा बँक OTP, PIN किंवा पासवर्ड कधीही विचारणार नाही.",
                     "Ha call fakt {business} sathi tumchya KYC tapshilanchi pushti karnyasathi aahe. "
                     "Aamhi tumcha bank OTP, PIN kinva password kadhihi vicharnar nahi."),
    "side_identity": ("मी Astra, {business} ची स्वयंचलित व्हॉइस असिस्टंट आहे. तुम्ही कधीही एखाद्या व्यक्तीशी बोलायला सांगू शकता.",
                      "Mi Astra, {business} chi swayamchalit voice assistant aahe. Tumhi kadhihi ekhadya vyaktishi bolayla sangu shakta."),
    "side_how_long": ("याला साधारण दोन मिनिटे लागतात.", "Yala sadharan don minite lagtat."),
    "side_wait": ("नक्की, सावकाश. तयार झाल्यावर 'पुढे चला' म्हणा.", "Nakki, saavkash. Tayar jhalyavar 'pudhe chala' mhana."),
    "side_other": ("या कॉलवर मी फक्त तुमच्या KYC तपशिलांच्या पुष्टीसाठी मदत करू शकते. "
                   "इतर कशासाठीही तुम्ही एखाद्या व्यक्तीशी बोलायला सांगू शकता.",
                   "Ya callvar mi fakt tumchya KYC tapshilanchya pushtisathi madat karu shakte. "
                   "Itar kashasathihi tumhi ekhadya vyaktishi bolayla sangu shakta."),
    "resume_declined": ("काही हरकत नाही. त्याऐवजी आम्ही तुम्हाला नंतर कॉल करू का?",
                        "Kahi harkat nahi. Tyaaivaji aamhi tumhala nantar call karu ka?"),
    "emp_angry": ("त्रासाबद्दल मनापासून माफी मागते. मी हे लवकर संपवते.", "Trasabaddal manapasun maafi magte. Mi he lavkar sampavte."),
    "emp_worried": ("मी पूर्णपणे समजू शकते. अशा कॉलवर काळजी घेणे चांगलेच आहे.",
                    "Mi poornapane samaju shakte. Asha callvar kaalji ghene changlech aahe."),
    "emp_confused": ("काही हरकत नाही, मी सोप्या भाषेत सांगते.", "Kahi harkat nahi, mi sopya bhashet sangte."),
    "emp_busy": ("नक्की, मी थोडक्यात आटोपते.", "Nakki, mi thodkyat aatopte."),
    "emp_sad": ("हे ऐकून खूप वाईट वाटले. आपण हे दुसऱ्या वेळी करू शकतो. मी तुम्हाला नंतर कॉल करू का?",
                "He aikun khup vait vatle. Aapan he dusrya veli karu shakto. Mi tumhala nantar call karu ka?"),
    "still_there": ("तुम्ही लाईनवर आहात का? सावकाश सांगा, मी ऐकत आहे.", "Tumhi linevar aahat ka? Saavkash sanga, mi aikat aahe."),
    "options_offer": ("मला तुम्हाला नीट मदत करायची आहे. "
                      "आपण KYC पुढे सुरू ठेवू शकतो, मी कर्मचाऱ्यांना तुम्हाला कॉल करायला सांगू शकते, किंवा मी नंतर परत कॉल करू शकते. "
                      "तुम्हाला काय आवडेल?",
                      "Mala tumhala neet madat karaychi aahe. "
                      "Aapan KYC pudhe suru thevu shakto, mi karmacharyanna tumhala call karayla sangu shakte, kinva mi nantar parat call karu shakte. "
                      "Tumhala kay aavdel?"),
    "continue_check_2": ("आता आपण तुमच्या KYC कडे परत जाऊया का?", "Aata aapan tumchya KYC kade parat jauya ka?"),
    "continue_check_3": ("आपण जिथे थांबलो होतो तिथून पुढे जाऊया का?", "Aapan jithe thamblo hoto tithun pudhe jauya ka?"),
    "take_your_time": ("काही हरकत नाही, सावकाश. तयार असाल तेव्हा फक्त 'पुढे चला' म्हणा.",
                       "Kahi harkat nahi, saavkash. Tayar asal tevha fakt 'pudhe chala' mhana."),
    "kb_which_details": ("फक्त काही छोट्या गोष्टी: तुमची जन्मतारीख, SMS ने पाठवलेला 4 अंकी कोड, आणि तुमचे नाव व पत्ता तपासणे. "
                         "याशिवाय काहीही नाही, आणि तुमचे बँक तपशील कधीच नाही.",
                         "Fakt kahi chhotya goshti: tumchi janmatarikh, SMS ne pathavlela 4 anki code, aani tumche naav va patta tapasne. "
                         "Yashivay kahihi nahi, aani tumche bank tapshil kadhich nahi."),
    "kb_why_kyc": ("KYC नियमांनुसार वित्तीय कंपन्यांना ग्राहकांचे तपशील अद्ययावत ठेवावे लागतात. "
                   "यामुळे तुमचे खाते सुरू राहते आणि गैरवापरापासून सुरक्षित राहते.",
                   "KYC niyamannusar vittiya kampanyanna grahakanche tapshil adyayavat thevave lagtat. "
                   "Yamule tumche khate suru rahte aani gairvaparapasun surakshit rahte."),
    "kb_if_not_done": ("तपशील निश्चित न झाल्यास, ते अपडेट होईपर्यंत तुमचे खाते थांबवले जाऊ शकते. आत्ता याला फक्त दोन मिनिटे लागतात.",
                       "Tapshil nishchit na jhalyas, te update hoiparyant tumche khate thambavle jau shakte. Aatta yala fakt don minite lagtat."),
    "kb_cost": ("याला काहीही शुल्क नाही. या कॉलवर आम्ही तुम्हाला कधीही पैसे भरायला सांगणार नाही.",
                "Yala kahihi shulk nahi. Ya callvar aamhi tumhala kadhihi paise bharayla sangnar nahi."),
    "kb_number_source": ("हा तुमच्या {business} खात्याशी नोंदणीकृत मोबाइल नंबर आहे.",
                         "Ha tumchya {business} khatyashi nondanikrut mobile number aahe."),
    "kb_branch": ("हो, तुम्ही ओळखपत्रासह शाखेतही जाऊ शकता. हा कॉल फक्त तुमची फेरी वाचवतो.",
                  "Ho, tumhi olakhpatrasah shakhetahi jau shakta. Ha call fakt tumchi feri vachavto."),
    "kb_data_safety": ("तुमचे तपशील फक्त {business} कडेच राहतात, ते एन्क्रिप्ट करून ठेवले जातात, आणि ठराविक कालावधीनंतर रेकॉर्डिंग हटवली जाते.",
                       "Tumche tapshil fakt {business} kadech rahtat, te encrypt karun thevle jatat, aani tharavik kalavadhinantar recording hatavli jate."),
    "kb_sms_code": ("हा कोड म्हणजे या कॉलदरम्यान {business} कडून आलेल्या SMS मधील 4 अंकी नंबर. "
                    "तो फक्त हा फोन तुमचाच आहे हे सिद्ध करतो. तो अजून आला नसेल, तर कृपया काही सेकंद थांबा.",
                    "Ha code mhanje ya call-darmyan {business} kadun aalelya SMS madhil 4 anki number. "
                    "To fakt ha phone tumchach aahe he siddha karto. To ajun aala nasel, tar krupaya kahi second thamba."),
    "kb_how_are_you": ("मी छान आहे, विचारल्याबद्दल धन्यवाद!", "Mi chhan aahe, vicharlyabaddal dhanyavaad!"),
    "kb_thanks": ("आनंद झाला, काही हरकत नाही!", "Aanand jhala, kahi harkat nahi!"),
    "kb_time": ("आत्ता वेळ {value} आहे.", "Aatta vel {value} aahe."),
    "kb_unknown": ("चांगला प्रश्न आहे, पण या कॉलवर मी ते पाहू शकत नाही. आज मी फक्त तुमच्या KYC साठी मदत करायला आहे.",
                   "Changla prashna aahe, pan ya callvar mi te pahu shakat nahi. Aaj mi fakt tumchya KYC sathi madat karayla aahe."),
}

NUMBERS = number_table("""
0 शून्य
1 एक
2 दोन
3 तीन
4 चार
5 पाच paach
6 सहा saha
7 सात
8 आठ
9 नऊ nau
10 दहा daha
11 अकरा akra|akara
12 बारा
13 तेरा
14 चौदा chauda
15 पंधरा pandhra
16 सोळा sola
17 सतरा
18 अठरा athra
19 एकोणीस ekonis|ekonees
20 वीस vees
21 एकवीस ekvis
22 बावीस bavis
23 तेवीस tevis
24 चोवीस chovis
25 पंचवीस panchvis
26 सव्वीस savvis
27 सत्तावीस sattavis
28 अठ्ठावीस atthavis
29 एकोणतीस ekontis
30 तीस
31 एकतीस ektis
32 बत्तीस
33 तेहेतीस tehetis
34 चौतीस
35 पस्तीस pastis
36 छत्तीस
37 सदतीस sadtis
38 अडतीस
39 एकोणचाळीस ekonchalis
40 चाळीस chalis
41 एक्केचाळीस ekkechalis
42 बेचाळीस bechalis
43 त्रेचाळीस trechalis
44 चव्वेचाळीस chavvechalis
45 पंचेचाळीस panchechalis
46 सेहेचाळीस sehechalis
47 सत्तेचाळीस sattechalis
48 अठ्ठेचाळीस atthechalis
49 एकोणपन्नास ekonpannas
50 पन्नास pannas
51 एक्कावन्न ekkavanna
52 बावन्न bavanna
53 त्रेपन्न trepanna
54 चोपन्न chopanna
55 पंचावन्न panchavanna
56 छप्पन्न chhappanna
57 सत्तावन्न sattavanna
58 अठ्ठावन्न atthavanna
59 एकोणसाठ ekonsath
60 साठ
61 एकसष्ठ eksashta
62 बासष्ठ basashta
63 त्रेसष्ठ tresashta
64 चौसष्ठ chausashta
65 पासष्ठ pasashta
66 सहासष्ठ sahasashta
67 सदुसष्ठ sadusashta
68 अडुसष्ठ adusashta
69 एकोणसत्तर ekonsattar
70 सत्तर
71 एक्काहत्तर ekkahattar
72 बाहत्तर bahattar
73 त्र्याहत्तर tryahattar
74 चौऱ्याहत्तर chauryahattar
75 पंच्याहत्तर panchyahattar
76 शहात्तर shahattar
77 सत्याहत्तर satyahattar
78 अठ्ठ्याहत्तर atthyahattar|athyahattar
79 एकोणऐंशी ekonainshi
80 ऐंशी ainshi
81 एक्क्याऐंशी ekkyainshi
82 ब्याऐंशी byainshi
83 त्र्याऐंशी tryainshi
84 चौऱ्याऐंशी chauryainshi
85 पंच्याऐंशी panchyainshi
86 शहाऐंशी shahainshi
87 सत्त्याऐंशी sattyainshi
88 अठ्ठ्याऐंशी atthyainshi
89 एकोणनव्वद ekonnavvad
90 नव्वद navvad
91 एक्क्याण्णव ekkyannav
92 ब्याण्णव byannav
93 त्र्याण्णव tryannav
94 चौऱ्याण्णव chauryannav
95 पंच्याण्णव panchyannav
96 शहाण्णव shahannav
97 सत्त्याण्णव sattyannav
98 अठ्ठ्याण्णव atthyannav
99 नव्व्याण्णव navvyannav
""")
# Years are said "एकोणीसशे अठ्ठ्याहत्तर" (19-hundred 78).
HUNDREDS = {"शंभर": 100, "shambhar": 100, "एकशे": 100, "दोनशे": 200, "तीनशे": 300, "चारशे": 400, "पाचशे": 500,
            "सहाशे": 600, "सातशे": 700, "आठशे": 800, "नऊशे": 900, "एकोणीसशे": 1900, "ekonisshe": 1900}
NUMBERS.pop("तेरा")  # Hindi "तेरा" = "your": only a number on Marathi calls (SCOPED)
SCALE_100 = {"शे"}
SCALE_1000 = {"हजार"}

WORDS = {
    "yes": {"होय", "बरोबर", "चालेल", "नक्की", "हो-हो", "hoy", "barobar", "chalel"},
    "no": {"नाही", "नाय", "नको", "चूक", "चुकीचे", "चुकीचं", "nako", "chuk", "chukiche"},
    "stop": {"थांबवा", "पुरे", "ठेवा", "ठेवतो", "ठेवते", "thambva"},
    "stop_ok": {"करा", "कॉल", "हा", "फोन", "आता", "kara", "aata"},
    "human": {"माणूस", "माणसाशी", "व्यक्ती", "व्यक्तीशी", "कर्मचारी", "manus", "manasashi", "karmachari"},
    "human_prefix": ("माणस", "कर्मचार"),
    "repeat": {"पुन्हा", "punha"},
    "lang_name": {"marathi", "मराठी", "मराठीत", "मराठीमध्ये", "ಮರಾಠಿ", "மராத்தி", "మరాఠీ"},
    "lang_prefix": "मराठी",
    "hints": {"aahe", "aahet", "majha", "majhe", "majhi", "maza", "maze", "tumhi", "mala", "nako", "barobar", "hoy", "sanga"},
    "devanagari_markers": {"आहे", "आहेत", "आहात", "नाही", "होय", "माझे", "माझा", "माझी", "माझं", "तुम्ही", "तुमचा", "तुमचे",
                           "मला", "आम्ही", "नको", "सांगा", "बरोबर", "करा", "झाले", "झालं", "कसे", "चालेल", "पुढे", "नंतर"},
    "later": {"नंतर", "उद्या", "संध्याकाळी", "nantar", "udya"},
    "call_words": {"करा", "kara"},
    "helper": {"मुलगा", "मुलगी", "बायको", "नवरा", "भाऊ", "बहीण", "वडील", "आई", "mulga", "mulgi", "bayko", "navra", "bhau", "bahin"},
    "backchannel": {"हं", "बरं"},
    "continue": {"पुढे", "चला", "सुरू", "चालू", "pudhe", "chala"},
    "q_any": {"काय", "कधी", "कोण", "कसे", "कसं", "कुठे", "किती", "कशासाठी", "कशाला", "kadhi", "kuthe", "kiti", "kashasathi"},
    "q_verbs": {"करणार", "कराल", "याल", "karnar", "karal"},
    "bot": {"यंत्र"},
    "who": {"कोण"},
    "purpose": {"कशासाठी", "कशाला", "kashasathi", "kashala"},
    "safety": {"फसवणूक", "फसवणुकीचा", "fasavnuk"},
    "again": {"उद्या", "पुन्हा", "नंतर", "udya", "punha", "nantar"},
    "come": {"याल", "yal"},
    "time": {"वेळ", "मिनिटे"},
    "how_much": {"किती", "kiti"},
    "wait": {"थांबा", "क्षण", "thamba"},
    "slow": {"हळू", "हळूहळू", "सावकाश", "सावकाशपणे", "halu", "haluhalu", "savkash"},
    "you": {"तुम्ही", "आपण", "tumhi"},
    "lead_fillers": {"माझे", "माझा", "नाव", "पत्ता", "majhe", "naav", "patta"},
    "trail_fillers": {"आहे", "aahe"},
    "angry": {"वैताग", "त्रास", "कंटाळा", "डोकं", "vaitag", "tras"},
    "worried": {"फसवणूक", "भीती", "bhiti"},
    "confused": {"समजले", "समजत", "कळले", "कळत"},
    "confused_always": {"गोंधळ"},
    "busy": {"घाईत", "लवकर", "गाडी", "ड्रायव्हिंग", "ghait", "lavkar"},
    "sad": {"दवाखान्यात", "रुग्णालयात", "आजारी", "वारले", "निधन", "अपघात", "aajari", "davakhanyat"},
    "details": {"तपशील", "माहिती", "tapshil", "mahiti"},
    "need": {"लागेल", "पाहिजे", "काय", "lagel", "pahije"},
    "kyc_why": {"कशाला", "आवश्यक", "गरज", "garaj"},
    "happen": {"होईल", "hoil"},
    "money": {"पैसे", "शुल्क", "फी", "paise"},
    "fee": {"शुल्क", "फी"},
    "number": set(),
    "from_where": {"कुठून", "मिळाला", "kuthun", "milala"},
    "branch": {"शाखा", "शाखेत"},
    "data": set(),
    "sms": {"मेसेज"},
    "not_come": {"आला", "आलेला", "aala"},
    "thanks": set(),
    "if": {"जर", "jar"},
}
# Marathi-only meanings: "हो" is yes (Hindi: "are"), "का" ends a question (Hindi: "of"), "दोन" = 2 ("don" is English).
SCOPED = {
    "yes": {"हो", "ho", "हां"},
    "backchannel": {"हो", "ho"},
    "q_any": {"का", "ka", "kay"},
    "purpose": {"का"},
    "kyc_why": {"का"},
    "numbers": {"तेरा": 13, "don": 2, "teen": 3, "char": 4, "saat": 7, "aath": 8, "bara": 12, "tera": 13, "satra": 17, "tees": 30,
                "battis": 32, "chhattis": 36, "adtis": 38, "saath": 60, "sattar": 70},
}
HOW_ARE_YOU = [("कसे", "आहात"), ("कसं", "आहात"), ("कसे", "आहे"), ("kase", "aahat")]
