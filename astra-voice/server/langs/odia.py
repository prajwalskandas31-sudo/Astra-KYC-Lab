"""Odia (ଓଡ଼ିଆ). Module is named `odia` because `or` is a Python keyword; CODE is "or"."""

from ._table import number_table

CODE, NAME, NATIVE_NAME, SCRIPT = "or", "Odia", "ଓଡ଼ିଆ", "Odia"
LOCALE = "or-IN"
SARVAM_CODE = "od-IN"      # Sarvam spells Odia "od-IN"
REVIEW = "draft, pending native-speaker review (new)"

MONTHS = ["ଜାନୁଆରୀ", "ଫେବୃଆରୀ", "ମାର୍ଚ୍ଚ", "ଅପ୍ରେଲ", "ମେ", "ଜୁନ", "ଜୁଲାଇ",
          "ଅଗଷ୍ଟ", "ସେପ୍ଟେମ୍ବର", "ଅକ୍ଟୋବର", "ନଭେମ୍ବର", "ଡିସେମ୍ବର"]

LINES = {
    "greeting": ("ନମସ୍କାର {name}, ମୁଁ {business}ରୁ Astra କହୁଛି।",
                 "Namaskaar {name}, mun {business}ru Astra kahuchhi."),
    "safety_notice": ("ଆପଣଙ୍କ ସୁରକ୍ଷା ପାଇଁ: ଆମେ କେବେ ବି ଆପଣଙ୍କ ବ୍ୟାଙ୍କ OTP, PIN, ପାସୱାର୍ଡ କିମ୍ବା ପୂରା କାର୍ଡ ନମ୍ବର ପଚାରିବୁ ନାହିଁ। "
                      "ଆମେ କେବଳ ଏହି କଲ୍ ସମୟରେ ପଠାଉଥିବା {business} କଲ୍ କୋଡ୍ ପଚାରିବୁ। "
                      "ଆପଣ ଯେକୌଣସି ସମୟରେ ଫୋନ୍ କାଟି ଆମ SMSରେ ଥିବା ନମ୍ବରକୁ ଫେରି କଲ୍ କରିପାରିବେ, କିମ୍ବା ଜଣେ ବ୍ୟକ୍ତିଙ୍କ ସହ କଥା ହେବାକୁ କହିପାରିବେ।",
                      "Aapanank surakshya paain: aame kebe bi aapanank bank OTP, PIN, password kimba poora card number pachaaribu naahin. "
                      "Aame kebala ehi call samayare pathaauthiba {business} call code pachaaribu. "
                      "Aapana jekounasi samayare phone kaati aama SMSre thiba numberku pheri call karipaaribe, kimba jane byaktinka saha katha hebaaku kahipaaribe."),
    "privacy_notice": ("ଏହି କଲ୍ ରେକର୍ଡ ହେଉଛି। ଉଦ୍ଦେଶ୍ୟ: {business} ପାଇଁ ଆପଣଙ୍କ KYC ବିବରଣୀ ଯାଞ୍ଚ କରିବା। "
                       "ଆମେ ରେକର୍ଡିଂ {retention} ଦିନ ରଖିବୁ, ତା'ପରେ ଡିଲିଟ୍ କରିଦେବୁ। "
                       "ଅଭିଯୋଗ ପାଇଁ ଆମ ଅଭିଯୋଗ ଅଧିକାରୀଙ୍କୁ {grievance}ରେ ଯୋଗାଯୋଗ କରନ୍ତୁ। "
                       "ଆପଣ ଯେକୌଣସି ସମୟରେ 'ବନ୍ଦ କରନ୍ତୁ' କହି ବନ୍ଦ କରିପାରିବେ। 'ଧୀରେ କୁହନ୍ତୁ' କିମ୍ବା 'ପରେ କଲ୍ କରନ୍ତୁ' ବି କହିପାରିବେ।",
                       "Ehi call record heuchhi. Uddeshya: {business} paain aapanank KYC bibarani jaanch kariba. "
                       "Aame recording {retention} dina rakhibu, taa'pare delete karidebu. "
                       "Abhijoga paain aama abhijoga adhikaarinku {grievance}re jogaajoga karantu. "
                       "Aapana jekounasi samayare 'bandha karantu' kahi bandha karipaaribe. 'Dheere kuhantu' kimba 'pare call karantu' bi kahipaaribe."),
    "consent_ask": ("ଆପଣ ଏହି ରେକର୍ଡ ହେଉଥିବା କଲ୍ ଜାରି ରଖିବାକୁ ରାଜି କି? ଦୟାକରି ହଁ କିମ୍ବା ନା କୁହନ୍ତୁ।",
                    "Aapana ehi record heuthiba call jaari rakhibaaku raaji ki? Dayaakari han kimba naa kuhantu."),
    "helper_ask": ("କେହି ଆପଣଙ୍କୁ ସାହାଯ୍ୟ କରୁଥିଲେ, ଆମେ ତାହା ଆପଣଙ୍କ ରେକର୍ଡରେ ଲେଖୁ। ଏହି କଲ୍‌ରେ ପରିବାରର କେହି ଆପଣଙ୍କୁ ସାହାଯ୍ୟ କରୁଛନ୍ତି କି?",
                   "Kehi aapanankku saahaajya karuthile, aame taahaa aapananka recordre lekhu. Ehi callre paribaarara kehi aapanaku saahaajya karuchhanti ki?"),
    "helper_noted": ("ଧନ୍ୟବାଦ। ସାହାଯ୍ୟକାରୀ କଲ୍‌ରେ ରହିପାରିବେ, କିନ୍ତୁ ଉତ୍ତର {name} ନିଜେ ଦେବେ। "
                     "ଆମେ {name}ଙ୍କ ପଞ୍ଜୀକୃତ ଫୋନ୍‌କୁ ଏକ କୋଡ୍ ମଧ୍ୟ ପଠାଇବୁ।",
                     "Dhanyabaad. Saahaajyakaari callre rahipaaribe, kintu uttara {name} nije debe. "
                     "Aame {name}nka panjeekruta phoneku eka code madhya pathaaibu."),
    "progress_start": ("ଏବେ କିଛି ଛୋଟ ଯାଞ୍ଚ, ପ୍ରାୟ ଦୁଇ ମିନିଟ୍ ଲାଗିବ।", "Ebe kichhi chhota jaancha, praaya dui minit laagiba."),
    "last_one": ("ଶେଷ ପ୍ରଶ୍ନ।", "Shesha prashna."),
    "yesno_only": ("ଦୟାକରି କେବଳ ହଁ କିମ୍ବା ନା କୁହନ୍ତୁ।", "Dayaakari kebala han kimba naa kuhantu."),
    "refused": ("କିଛି ଅସୁବିଧା ନାହିଁ, ଆମେ ଆଗକୁ ବଢ଼ିବୁ ନାହିଁ। ଆପଣଙ୍କ ସମୟ ପାଇଁ ଧନ୍ୟବାଦ। ନମସ୍କାର।",
                "Kichhi asubidha naahin, aame aagaku badhibu naahin. Aapanank samaya paain dhanyabaad. Namaskaar."),
    "stopped": ("ଠିକ୍ ଅଛି, ମୁଁ କଲ୍ ବନ୍ଦ କରିଦେଲି। ଆଉ କିଛି ପଚାରିବି ନାହିଁ। ଧନ୍ୟବାଦ। ନମସ୍କାର।",
                "Thik achhi, mun call bandha karideli. Aau kichhi pachaaribi naahin. Dhanyabaad. Namaskaar."),
    "callback_ok": ("କିଛି ଅସୁବିଧା ନାହିଁ। ଆମେ ଆପଣଙ୍କୁ ପରେ କଲ୍ କରିବୁ। ଧନ୍ୟବାଦ। ନମସ୍କାର।",
                    "Kichhi asubidha naahin. Aame aapananku pare call karibu. Dhanyabaad. Namaskaar."),
    "slower_ok": ("ନିଶ୍ଚୟ, ମୁଁ ଧୀରେ କହିବି।", "Nishchaya, mun dheere kahibi."),
    "thanks": ("ଧନ୍ୟବାଦ।", "Dhanyabaad."),
    "astra_id_notice": ("ଆବଶ୍ୟକ ହେଲେ, ଆମେ ଆପଣଙ୍କ 4 ଅଙ୍କର Astra ID ମଧ୍ୟ ପଚାରିପାରୁ। ଏହା ଆପଣଙ୍କ ଶାଖା ଆପଣଙ୍କୁ ସିଧାସଳଖ, ସ୍ଲିପ୍ କିମ୍ବା ପାସବୁକ୍ ମୋହରରେ ଦେଇଛି। ଆମେ ଏହାକୁ କେବେ ବି SMS ରେ ପଠାଉ ନାହିଁ, ଏବଂ ଏହା ବ୍ୟାଙ୍କ OTP ନୁହେଁ।", "Aabashyaka hele, aame aapananka 4 ankara Astra ID madhya pacharipaaru. Ehaa aapananka shaakhaa aapananku sidhaasalakha, slip kimbaa passbook moharare deichhi. Aame ehaaku kebe bi SMS re pathaau naahin, ebam ehaa bank OTP nuhen."),
    "astra_id_ask": ("ଦୟାକରି ଆପଣଙ୍କ 4 ଅଙ୍କର Astra ID କୁହନ୍ତୁ। ଏହା ଆପଣଙ୍କ ଶାଖାର ସ୍ଲିପ୍ କିମ୍ବା ପାସବୁକ୍ ମୋହରରେ ଅଛି।", "Dayaakari aapananka 4 ankara Astra ID kuhantu. Ehaa aapananka shaakhaara slip kimbaa passbook moharare achhi."),
    "astra_id_ask_extra": ("ଅଧିକ ସୁରକ୍ଷା ପାଇଁ, ଦୟାକରି ଆପଣଙ୍କ ଶାଖା ସ୍ଲିପ୍‌ର 4 ଅଙ୍କର Astra ID ମଧ୍ୟ କୁହନ୍ତୁ।", "Adhika surakshaa paain, dayaakari aapananka shaakhaa slipra 4 ankara Astra ID madhya kuhantu."),
    "astra_id_rephrase": ("ଦୟାକରି ଆପଣଙ୍କ Astra ID ର 4ଟି ଅଙ୍କ ଗୋଟି ଗୋଟି କରି କୁହନ୍ତୁ।", "Dayaakari aapananka Astra ID ra 4ti anka goti goti kari kuhantu."),
    "astra_id_wrong": ("ଏହି Astra ID ଆମ ରେକର୍ଡ ସହ ମେଳ ଖାଉନାହିଁ। ଦୟାକରି ସ୍ଲିପ୍ ଦେଖି ଆଉ ଥରେ କୁହନ୍ତୁ।", "Ehi Astra ID aama record saha mela khaaunaahin. Dayaakari slip dekhi aau thare kuhantu."),
    "astra_id_ok": ("ଧନ୍ୟବାଦ, ଆପଣଙ୍କ Astra ID ମେଳ ଖାଉଛି।", "Dhanyabaada, aapananka Astra ID mela khaauchhi."),
    "astra_id_none": ("କିଛି ଅସୁବିଧା ନାହିଁ।", "Kichhi asubidhaa naahin."),
    "dob_ask": ("ଏହା ଆପଣ ବୋଲି ନିଶ୍ଚିତ କରିବା ପାଇଁ, ଦୟାକରି ଆପଣଙ୍କ ଜନ୍ମ ତାରିଖ କୁହନ୍ତୁ। ଉଦାହରଣ ସ୍ୱରୂପ: 03 ଜୁନ 2000।",
                "Ehaa aapana boli nishchita kariba paain, dayaakari aapanank janma taarikha kuhantu. Udaaharana swaroopa: 03 June 2000."),
    "dob_rephrase": ("ଜନ୍ମ ତାରିଖ ଏମିତି କୁହନ୍ତୁ: 03 ଜୁନ 2000।", "Janma taarikha emiti kuhantu: 03 June 2000."),
    "dob_options": ("କେବଳ ସଂଖ୍ୟା କୁହନ୍ତୁ: ପ୍ରଥମେ ଦିନ, ତା'ପରେ ମାସ, ତା'ପରେ ବର୍ଷ।",
                    "Kebala sankhya kuhantu: prathame dina, taa'pare maasa, taa'pare barsha."),
    "heard": ("ମୁଁ ଶୁଣିଲି: {value}।", "Mun shunili: {value}."),
    "match": ("ଏହା ଆମ ରେକର୍ଡ ସହ ମେଳ ଖାଉଛି।", "Ehaa aama record saha mela khaauchhi."),
    "no_match": ("ଏହା ଆମ ରେକର୍ଡ ସହ ମେଳ ଖାଉନାହିଁ।", "Ehaa aama record saha mela khaaunaahin."),
    "pan_ask": ("ଦୟାକରି ଆପଣଙ୍କ PAN କାର୍ଡର ଶେଷ ଚାରିଟି ଅଙ୍କ କୁହନ୍ତୁ।", "Dayaakari aapanank PAN cardra shesha chaariti anka kuhantu."),
    "pan_rephrase": ("ଦୟାକରି PAN କାର୍ଡର ଚାରିଟି ଅଙ୍କ ଗୋଟିଏ ଗୋଟିଏ କରି କୁହନ୍ତୁ।", "Dayaakari PAN cardra chaariti anka gotie gotie kari kuhantu."),
    "pan_options": ("କେବଳ ଚାରିଟି ଅଙ୍କ କୁହନ୍ତୁ, ଯେମିତି: 1, 2, 3, 4।", "Kebala chaariti anka kuhantu, jemiti: 1, 2, 3, 4."),
    "otp_ask": ("ମୁଁ ଏବେ ଆପଣଙ୍କ ପଞ୍ଜୀକୃତ ମୋବାଇଲ୍ ନମ୍ବରକୁ {business}ରୁ 4 ଅଙ୍କର କଲ୍ କୋଡ୍ ଥିବା ଏକ SMS ପଠାଇଲି। "
                "ଦୟାକରି ସେହି 4ଟି ଅଙ୍କ ମୋତେ ପଢ଼ି ଶୁଣାନ୍ତୁ।",
                "Mun ebe aapanank panjeekruta mobile numberku {business}ru 4 ankara call code thiba eka SMS pathaaili. "
                "Dayaakari sehi 4ti anka mote padhi shunaantu."),
    "otp_rephrase": ("ଦୟାକରି {business}ର SMS ଖୋଲି 4ଟି ଅଙ୍କ ଗୋଟିଏ ଗୋଟିଏ କରି ପଢ଼ନ୍ତୁ।",
                     "Dayaakari {business}ra SMS kholi 4ti anka gotie gotie kari padhantu."),
    "otp_ok": ("ଧନ୍ୟବାଦ, କୋଡ୍ ଠିକ୍ ଅଛି।", "Dhanyabaad, code thik achhi."),
    "otp_wrong": ("ସେହି କୋଡ୍ ଠିକ୍ ନୁହେଁ।", "Sehi code thik nuhen."),
    "otp_unavailable": ("ମୁଁ ଏବେ SMS କୋଡ୍ ପଠାଇ ପାରିଲି ନାହିଁ, ତେଣୁ ଆମର ଜଣେ କର୍ମଚାରୀ ଏହି କଲ୍ ପୁଣି ଯାଞ୍ଚ କରିବେ।",
                        "Mun ebe SMS code pathaai paarili naahin, tenu aamara jane karmachaari ehi call puni jaanch karibe."),
    "verify_failed": ("ଦୁଃଖିତ, ମୁଁ ଆପଣଙ୍କ ପରିଚୟ ନିଶ୍ଚିତ କରିପାରିଲି ନାହିଁ। {business}ର ଜଣେ କର୍ମଚାରୀ ଆପଣଙ୍କୁ ଫେରି କଲ୍ କରିବେ। ନମସ୍କାର।",
                      "Duhkhita, mun aapanank parichaya nishchita karipaarili naahin. {business}ra jane karmachaari aapananku pheri call karibe. Namaskaar."),
    "confirm_name": ("ଆମ ରେକର୍ଡରେ ଆପଣଙ୍କ ନାମ {value} ଅଛି। ଏହା ଠିକ୍ କି?",
                     "Aama recordre aapanank naama {value} achhi. Ehaa thik ki?"),
    "confirm_address": ("ଆମ ରେକର୍ଡରେ ଆପଣଙ୍କ ଠିକଣା {value} ଅଛି। ଏହା ଠିକ୍ କି?",
                        "Aama recordre aapanank thikana {value} achhi. Ehaa thik ki?"),
    "ask_correct_name": ("ଠିକ୍ ଅଛି। ଦୟାକରି ଆପଣଙ୍କ ଠିକ୍ ନାମ କୁହନ୍ତୁ।", "Thik achhi. Dayaakari aapanank thik naama kuhantu."),
    "ask_correct_address": ("ଠିକ୍ ଅଛି। ଦୟାକରି ଆପଣଙ୍କ ଠିକ୍ ଠିକଣା କୁହନ୍ତୁ।", "Thik achhi. Dayaakari aapanank thik thikana kuhantu."),
    "correction_repeat": ("ମୁଁ ଶୁଣିଲି: {value}। ଏହା ଠିକ୍ କି?", "Mun shunili: {value}. Ehaa thik ki?"),
    "correction_saved": ("ଧନ୍ୟବାଦ, ଆମ କର୍ମଚାରୀମାନେ ଅପଡେଟ୍ କରିବା ପାଇଁ ମୁଁ ଏହା ନୋଟ୍ କରିଦେଲି।",
                         "Dhanyabaad, aama karmachaarimaane update kariba paain mun ehaa note karideli."),
    "closing_ok": ("ଆପଣଙ୍କ ସମସ୍ତ ବିବରଣୀ ଯାଞ୍ଚ ହୋଇଗଲା। ଧନ୍ୟବାଦ, {name}। ଆପଣଙ୍କ ଦିନ ଶୁଭ ହେଉ। ନମସ୍କାର।",
                   "Aapanank samasta bibarani jaanch hoigalaa. Dhanyabaad, {name}. Aapanank dina shubha heu. Namaskaar."),
    "closing_corrections": ("ଧନ୍ୟବାଦ, {name}। ଆପଣଙ୍କ ବିବରଣୀ ଯାଞ୍ଚ ହୋଇଗଲା, ଏବଂ ଆପଣଙ୍କ ସଂଶୋଧନ ଆମ କର୍ମଚାରୀମାନେ ଦେଖିବେ। ନମସ୍କାର।",
                            "Dhanyabaad, {name}. Aapanank bibarani jaanch hoigalaa, ebam aapanank sanshodhana aama karmachaarimaane dekhibe. Namaskaar."),
    "handoff": ("ନିଶ୍ଚୟ। ମୁଁ {business}ର ଜଣେ କର୍ମଚାରୀଙ୍କୁ ଆପଣଙ୍କୁ କଲ୍ କରିବାକୁ କହିବି। ଧନ୍ୟବାଦ। ନମସ୍କାର।",
                "Nishchaya. Mun {business}ra jane karmachaarinku aapananku call karibaaku kahibi. Dhanyabaad. Namaskaar."),
    "too_many": ("ଦୁଃଖିତ, ମୋତେ ବୁଝିବାରେ ଅସୁବିଧା ହେଉଛି। ଜଣେ କର୍ମଚାରୀ ଆପଣଙ୍କୁ ଫେରି କଲ୍ କରିବେ। ନମସ୍କାର।",
                 "Duhkhita, mote bujhibaare asubidha heuchhi. Jane karmachaari aapananku pheri call karibe. Namaskaar."),
    "sorry_hear": ("ଦୁଃଖିତ, ମୁଁ ଶୁଣିପାରିଲି ନାହିଁ। ଆଉ ଥରେ କହିବେ କି?", "Duhkhita, mun shunipaarili naahin. Aau thare kahibe ki?"),
    "no_answer_end": ("ମୁଁ ଏବେ ବି ଆପଣଙ୍କୁ ଶୁଣିପାରୁନାହିଁ। ଆମେ ପରେ ପୁଣି କଲ୍ କରିବୁ। ନମସ୍କାର।",
                      "Mun ebe bi aapananku shunipaarunaahin. Aame pare puni call karibu. Namaskaar."),
    "unclear": ("ଦୁଃଖିତ, ମୁଁ ବୁଝିପାରିଲି ନାହିଁ।", "Duhkhita, mun bujhipaarili naahin."),
    "lang_offer": ("ଅନ୍ୟ ଭାଷାରେ କଥା ହେବାକୁ ଚାହିଁଲେ, କେବଳ ସେହି ଭାଷାର ନାମ କୁହନ୍ତୁ।", "Anya bhaashaare katha hebaaku chaahinle, kebala sehi bhaashaara naama kuhantu."),
    "lang_switched": ("ନିଶ୍ଚୟ, ଆସନ୍ତୁ ଓଡ଼ିଆରେ କଥା ହେବା।", "Nishchaya, aasantu Odiaare katha heba."),
    "resume_bridge": ("ମୁଁ ଯେଉଁଠି ଅଟକିଥିଲି, ସେଠାରୁ:", "Mun jeunthi atakithili, sethaaru:"),
    "continue_check": ("ଆମେ ଆଗକୁ ବଢ଼ିବା କି?", "Aame aagaku badhiba ki?"),
    "finish_notice_first": ("ଟିକେ ରହନ୍ତୁ, ପ୍ରଥମେ ମୁଁ ସୂଚନା ଶେଷ କରେ।", "Tike rahantu, prathame mun soochana shesha kare."),
    "side_future_call": ("ହଁ, ଆପଣ ଚାହିଁଲେ ଆମେ ପୁଣି କଲ୍ କରିପାରିବୁ। ଯେକୌଣସି ସମୟରେ 'ପରେ କଲ୍ କରନ୍ତୁ' କୁହନ୍ତୁ।",
                         "Han, aapana chaahinle aame puni call karipaaribu. Jekounasi samayare 'pare call karantu' kuhantu."),
    "side_purpose": ("ଏହି କଲ୍ କେବଳ {business} ପାଇଁ ଆପଣଙ୍କ KYC ବିବରଣୀ ଯାଞ୍ଚ କରିବା ପାଇଁ। "
                     "ଆମେ କେବେ ବି ଆପଣଙ୍କ ବ୍ୟାଙ୍କ OTP, PIN କିମ୍ବା ପାସୱାର୍ଡ ପଚାରିବୁ ନାହିଁ।",
                     "Ehi call kebala {business} paain aapanank KYC bibarani jaanch kariba paain. "
                     "Aame kebe bi aapanank bank OTP, PIN kimba password pachaaribu naahin."),
    "side_identity": ("ମୁଁ Astra, {business}ର ସ୍ୱୟଂଚାଳିତ ଭଏସ୍ ସହାୟକ। ଆପଣ ଯେକୌଣସି ସମୟରେ ଜଣେ ବ୍ୟକ୍ତିଙ୍କ ସହ କଥା ହେବାକୁ କହିପାରିବେ।",
                      "Mun Astra, {business}ra swayamchaalita voice sahaayaka. Aapana jekounasi samayare jane byaktinka saha katha hebaaku kahipaaribe."),
    "side_how_long": ("ଏଥିରେ ପ୍ରାୟ ଦୁଇ ମିନିଟ୍ ଲାଗିବ।", "Ethire praaya dui minute laagiba."),
    "side_wait": ("ନିଶ୍ଚୟ, ଧୀରେ ସୁସ୍ଥେ। ପ୍ରସ୍ତୁତ ହେଲେ 'ଆଗକୁ ଚାଲନ୍ତୁ' କୁହନ୍ତୁ।",
                  "Nishchaya, dheere susthe. Prastuta hele 'aagaku chaalantu' kuhantu."),
    "side_other": ("ଏହି କଲ୍‌ରେ ମୁଁ କେବଳ ଆପଣଙ୍କ KYC ବିବରଣୀ ଯାଞ୍ଚରେ ସାହାଯ୍ୟ କରିପାରିବି। "
                   "ଅନ୍ୟ କିଛି ପାଇଁ ଆପଣ ଜଣେ ବ୍ୟକ୍ତିଙ୍କ ସହ କଥା ହେବାକୁ କହିପାରିବେ।",
                   "Ehi callre mun kebala aapanank KYC bibarani jaanchare saahaajya karipaaribi. "
                   "Anya kichhi paain aapana jane byaktinka saha katha hebaaku kahipaaribe."),
    "resume_declined": ("କିଛି ଅସୁବିଧା ନାହିଁ। ତା' ବଦଳରେ ଆମେ ଆପଣଙ୍କୁ ପରେ କଲ୍ କରିବୁ କି?", "Kichhi asubidha naahin. Taa' badalare aame aapananku pare call karibu ki?"),
    "emp_angry": ("ଅସୁବିଧା ପାଇଁ ସତରେ ଦୁଃଖିତ। ମୁଁ ଏହା ଶୀଘ୍ର ଶେଷ କରିବି।", "Asubidha paain satare duhkhita. Mun ehaa sheeghra shesha karibi."),
    "emp_worried": ("ମୁଁ ପୂରା ବୁଝୁଛି। ଏଭଳି କଲ୍‌ରେ ସାବଧାନ ରହିବା ଭଲ କଥା।", "Mun poora bujhuchhi. Ebhali callre saabadhaana rahiba bhala katha."),
    "emp_confused": ("କିଛି ଅସୁବିଧା ନାହିଁ, ମୁଁ ସହଜରେ କହୁଛି।", "Kichhi asubidha naahin, mun sahajare kahuchhi."),
    "emp_busy": ("ନିଶ୍ଚୟ, ମୁଁ ସଂକ୍ଷେପରେ କରିବି।", "Nishchaya, mun sankshepare karibi."),
    "emp_sad": ("ଏହା ଶୁଣି ବହୁତ ଦୁଃଖ ଲାଗିଲା। ଆମେ ଏହା ଅନ୍ୟ ସମୟରେ କରିପାରିବା। ମୁଁ ଆପଣଙ୍କୁ ପରେ କଲ୍ କରିବି କି?",
                "Ehaa shuni bahuta duhkha laagilaa. Aame ehaa anya samayare karipaariba. Mun aapananku pare call karibi ki?"),
    "still_there": ("ଆପଣ ଲାଇନ୍‌ରେ ଅଛନ୍ତି କି? ଧୀରେ ସୁସ୍ଥେ କୁହନ୍ତୁ, ମୁଁ ଶୁଣୁଛି।", "Aapana lineare achhanti ki? Dheere susthe kuhantu, mun shunuchhi."),
    "options_offer": ("ମୁଁ ଆପଣଙ୍କୁ ଠିକ୍ ଭାବେ ସାହାଯ୍ୟ କରିବାକୁ ଚାହୁଁଛି। "
                      "ଆମେ KYC ଜାରି ରଖିପାରିବା, ମୁଁ ଜଣେ କର୍ମଚାରୀଙ୍କୁ ଆପଣଙ୍କୁ କଲ୍ କରିବାକୁ କହିପାରିବି, କିମ୍ବା ମୁଁ ପରେ କଲ୍ କରିପାରିବି। "
                      "ଆପଣ କ'ଣ ଚାହିଁବେ?",
                      "Mun aapananku thik bhaabe saahaajya karibaaku chaahunchhi. "
                      "Aame KYC jaari rakhipaariba, mun jane karmachaarinku aapananku call karibaaku kahipaaribi, kimba mun pare call karipaaribi. "
                      "Aapana ka'na chaahinbe?"),
    "continue_check_2": ("ଏବେ ଆମେ ଆପଣଙ୍କ KYCକୁ ଫେରିବା କି?", "Ebe aame aapanank KYCku pheriba ki?"),
    "continue_check_3": ("ଯେଉଁଠି ଅଟକିଥିଲୁ, ସେଠାରୁ ଆଗକୁ ବଢ଼ିବା କି?", "Jeunthi atakithilu, sethaaru aagaku badhiba ki?"),
    "take_your_time": ("କିଛି ଅସୁବିଧା ନାହିଁ, ଧୀରେ ସୁସ୍ଥେ। ପ୍ରସ୍ତୁତ ହେଲେ କେବଳ 'ଆଗକୁ ଚାଲନ୍ତୁ' କୁହନ୍ତୁ।",
                       "Kichhi asubidha naahin, dheere susthe. Prastuta hele kebala 'aagaku chaalantu' kuhantu."),
    "kb_which_details": ("କେବଳ କିଛି ଛୋଟ କଥା: ଆପଣଙ୍କ ଜନ୍ମ ତାରିଖ, SMS ଦ୍ୱାରା ପଠାଯାଇଥିବା 4 ଅଙ୍କର କୋଡ୍, ଏବଂ ଆପଣଙ୍କ ନାମ ଓ ଠିକଣା ଯାଞ୍ଚ। "
                         "ଆଉ କିଛି ନୁହେଁ, ଏବଂ କେବେ ବି ଆପଣଙ୍କ ବ୍ୟାଙ୍କ ବିବରଣୀ ନୁହେଁ।",
                         "Kebala kichhi chhota katha: aapanank janma taarikha, SMS dwaaraa pathaajaaithiba 4 ankara code, ebam aapanank naama o thikana jaanch. "
                         "Aau kichhi nuhen, ebam kebe bi aapanank bank bibarani nuhen."),
    "kb_why_kyc": ("KYC ନିୟମ ଅନୁସାରେ ଆର୍ଥିକ ସଂସ୍ଥାମାନଙ୍କୁ ଗ୍ରାହକଙ୍କ ବିବରଣୀ ଅଦ୍ୟତନ ରଖିବାକୁ ପଡ଼େ। "
                   "ଏହା ଆପଣଙ୍କ ଖାତାକୁ ସକ୍ରିୟ ଏବଂ ଅପବ୍ୟବହାରରୁ ସୁରକ୍ଷିତ ରଖେ।",
                   "KYC niyama anusaare aarthika sansthaamaananku graahakanka bibarani adyatana rakhibaaku pade. "
                   "Ehaa aapanank khaataaku sakriya ebam apabyabahaararu surakshita rakhe."),
    "kb_if_not_done": ("ବିବରଣୀ ଯାଞ୍ଚ ନ ହେଲେ, ଅପଡେଟ୍ ହେବା ପର୍ଯ୍ୟନ୍ତ ଆପଣଙ୍କ ଖାତା ଅଟକି ଯାଇପାରେ। ଏବେ ଏଥିରେ କେବଳ ଦୁଇ ମିନିଟ୍ ଲାଗେ।",
                       "Bibarani jaanch na hele, update heba parjyanta aapanank khaataa ataki jaaipaare. Ebe ethire kebala dui minute laage."),
    "kb_cost": ("ଏଥିପାଇଁ କୌଣସି ଶୁଳ୍କ ନାହିଁ। ଏହି କଲ୍‌ରେ ଆମେ କେବେ ବି ଆପଣଙ୍କୁ ଟଙ୍କା ଦେବାକୁ କହିବୁ ନାହିଁ।",
                "Ethipaain kounasi shulka naahin. Ehi callre aame kebe bi aapananku tanka debaaku kahibu naahin."),
    "kb_number_source": ("ଏହା ଆପଣଙ୍କ {business} ଖାତାରେ ପଞ୍ଜୀକୃତ ମୋବାଇଲ୍ ନମ୍ବର।", "Ehaa aapanank {business} khaataare panjeekruta mobile number."),
    "kb_branch": ("ହଁ, ଆପଣ ପରିଚୟ ପତ୍ର ନେଇ ଶାଖାକୁ ମଧ୍ୟ ଯାଇପାରିବେ। ଏହି କଲ୍ କେବଳ ଆପଣଙ୍କ ଯାତ୍ରା ବଞ୍ଚାଏ।",
                  "Han, aapana parichaya patra nei shaakhaaku madhya jaaipaaribe. Ehi call kebala aapanank jaatraa banchaae."),
    "kb_data_safety": ("ଆପଣଙ୍କ ବିବରଣୀ କେବଳ {business} ପାଖରେ ରହେ, ଏନକ୍ରିପ୍ଟ କରି ରଖାଯାଏ, ଏବଂ ନିର୍ଦ୍ଧାରିତ ସମୟ ପରେ ରେକର୍ଡିଂ ଡିଲିଟ୍ କରାଯାଏ।",
                       "Aapanank bibarani kebala {business} paakhare rahe, encrypt kari rakhaajaae, ebam nirddhaarita samaya pare recording delete karaajaae."),
    "kb_sms_code": ("କୋଡ୍ ହେଉଛି ଏହି କଲ୍ ସମୟରେ {business}ରୁ ଆସିଥିବା SMSର 4 ଅଙ୍କର ନମ୍ବର। "
                    "ଏହା କେବଳ ପ୍ରମାଣ କରେ ଯେ ଏହି ଫୋନ୍ ଆପଣଙ୍କର। ଯଦି ଏଯାଏଁ ଆସିନାହିଁ, ଦୟାକରି କିଛି ସେକେଣ୍ଡ ଅପେକ୍ଷା କରନ୍ତୁ।",
                    "Code heuchhi ehi call samayare {business}ru aasithiba SMSra 4 ankara number. "
                    "Ehaa kebala pramaana kare je ehi phone aapanankara. Jadi ejaaen aasinaahin, dayaakari kichhi second apekshyaa karantu."),
    "kb_how_are_you": ("ମୁଁ ଭଲ ଅଛି, ପଚାରିଥିବାରୁ ଧନ୍ୟବାଦ!", "Mun bhala achhi, pachaarithibaaru dhanyabaad!"),
    "kb_thanks": ("ଆପଣଙ୍କୁ ସ୍ୱାଗତ, ଖୁସି ଲାଗିଲା!", "Aapananku swaagata, khusi laagilaa!"),
    "kb_time": ("ଏବେ ସମୟ {value}।", "Ebe samaya {value}."),
    "kb_unknown": ("ଭଲ ପ୍ରଶ୍ନ, କିନ୍ତୁ ଏହି କଲ୍‌ରେ ମୁଁ ତାହା ଦେଖିପାରିବି ନାହିଁ। ଆଜି ମୁଁ କେବଳ ଆପଣଙ୍କ KYCରେ ସାହାଯ୍ୟ ପାଇଁ ଅଛି।",
                   "Bhala prashna, kintu ehi callre mun taahaa dekhipaaribi naahin. Aaji mun kebala aapanank KYCre saahaajya paain achhi."),
}

NUMBERS = number_table("""
0 ଶୂନ ଶୂନ୍ୟ
1 ଏକ
2 ଦୁଇ
3 ତିନି
4 ଚାରି
5 ପାଞ୍ଚ
6 ଛଅ
7 ସାତ
8 ଆଠ
9 ନଅ
10 ଦଶ
11 ଏଗାର
12 ବାର
13 ତେର
14 ଚଉଦ
15 ପନ୍ଦର
16 ଷୋହଳ
17 ସତର
18 ଅଠର
19 ଊଣେଇଶି ଉଣେଇଶି ଉଣେଇଶ ଊଣେଇଶ
20 କୋଡ଼ିଏ କୋଡିଏ
21 ଏକୋଇଶି
22 ବାଇଶି
23 ତେଇଶି
24 ଚବିଶି
25 ପଚିଶି
26 ଛବିଶି
27 ସତାଇଶି
28 ଅଠାଇଶି
29 ଅଣତିରିଶି
30 ତିରିଶି
31 ଏକତିରିଶି
32 ବତିଶି
33 ତେତିଶି
34 ଚଉତିରିଶି
35 ପଞ୍ଚତିରିଶି
36 ଛତିଶି
37 ସଇଁତିରିଶି
38 ଅଠତିରିଶି
39 ଅଣଚାଳିଶି
40 ଚାଳିଶି
41 ଏକଚାଳିଶି
42 ବୟାଳିଶି
43 ତେୟାଳିଶି
44 ଚଉରାଳିଶି
45 ପଞ୍ଚଚାଳିଶି
46 ଛୟାଳିଶି
47 ସତଚାଳିଶି
48 ଅଠଚାଳିଶି
49 ଅଣଚାଶ
50 ପଚାଶ
51 ଏକାବନ
52 ବାଉନ
53 ତେପନ
54 ଚଉବନ
55 ପଞ୍ଚାବନ
56 ଛପନ
57 ସତାବନ
58 ଅଠାବନ
59 ଅଣଷଠି
60 ଷାଠିଏ ଷାଠି
61 ଏକଷଠି
62 ବାଷଠି
63 ତେଷଠି
64 ଚଉଷଠି
65 ପଞ୍ଚଷଠି
66 ଛଅଷଠି
67 ସତଷଠି
68 ଅଠଷଠି
69 ଅଣସ୍ତରି
70 ସତୁରି
71 ଏକସ୍ତରି
72 ବାସ୍ତରି
73 ତେସ୍ତରି
74 ଚଉସ୍ତରି
75 ପଞ୍ଚସ୍ତରି
76 ଛଅସ୍ତରି
77 ସତସ୍ତରି
78 ଅଠସ୍ତରି
79 ଅଣାଅଶୀ
80 ଅଶୀ
81 ଏକାଅଶୀ
82 ବୟାଅଶୀ
83 ତେୟାଅଶୀ
84 ଚଉରାଅଶୀ
85 ପଞ୍ଚାଅଶୀ
86 ଛୟାଅଶୀ
87 ସତାଅଶୀ
88 ଅଠାଅଶୀ
89 ଅଣାନବେ
90 ନବେ
91 ଏକାନବେ
92 ବୟାନବେ
93 ତେୟାନବେ
94 ଚଉରାନବେ
95 ପଞ୍ଚାନବେ
96 ଛୟାନବେ
97 ସତାନବେ
98 ଅଠାନବେ
99 ଅନେଶତ
""")
# Years: "ଉଣେଇଶ ଶହ ଅଠସ୍ତରି" (19 x 100 + 78), "ଦୁଇ ହଜାର ପାଞ୍ଚ".
HUNDREDS = {"ଶହେ": 100}
SCALE_100 = {"ଶହ", "ଶ"}
SCALE_1000 = {"ହଜାର"}

WORDS = {
    "yes": {"ହଁ", "ହଁ।", "ହଉ", "ଠିକ୍", "ଠିକ", "ନିଶ୍ଚୟ", "ଆଜ୍ଞା", "han", "hau", "aagyan"},
    "no": {"ନା", "ନାହିଁ", "ନୁହେଁ", "ନାଇଁ", "ଭୁଲ୍", "ଭୁଲ", "naahin", "nuhen"},
    "stop": {"ବନ୍ଦ", "ରଖନ୍ତୁ", "ରଖୁଛି", "ଥାଉ", "bandha"},
    "stop_ok": {"କରନ୍ତୁ", "କର", "ଏବେ", "କଲ୍", "ଫୋନ୍", "karantu", "ebe"},
    "human": {"ମଣିଷ", "ବ୍ୟକ୍ତି", "ବ୍ୟକ୍ତିଙ୍କ", "କର୍ମଚାରୀ", "ଅଧିକାରୀ", "manisha", "karmachaari"},
    "human_prefix": ("ମଣିଷ", "କର୍ମଚାର"),
    "repeat": {"କ'ଣ", "କଣ", "ପୁଣି", "ଆଉଥରେ", "puni"},
    "lang_name": {"odia", "oriya", "ଓଡ଼ିଆ", "ଓଡିଆ", "ଓଡ଼ିଆରେ", "ओड़िया", "उड़िया", "ಒಡಿಯಾ", "ஒடியா", "ఒడియా"},
    "lang_prefix": "ଓଡ",
    "hints": {"mun", "mora", "mote", "aapana", "aapananka", "achhi", "naahin", "kahuchhi", "bhala", "hau", "kana"},
    "later": {"ପରେ", "କାଲି", "ସନ୍ଧ୍ୟାରେ", "pare", "kaali"},
    "busy_word": {"ବ୍ୟସ୍ତ", "byasta"},
    "call_words": {"କଲ୍", "ଫୋନ୍", "କରିବେ"},
    "helper": {"ପୁଅ", "ଝିଅ", "ସ୍ତ୍ରୀ", "ସ୍ୱାମୀ", "ଭାଇ", "ଭଉଣୀ", "ବାପା", "ମା", "pua", "jhia", "bhai", "bhauni"},
    "backchannel": {"ହଁ", "ହଉ", "ହମ୍", "ଠିକ୍", "ଆଚ୍ଛା"},
    "continue": {"ଆଗକୁ", "ଚାଲନ୍ତୁ", "ଜାରି", "କୁହନ୍ତୁ", "aagaku", "chaalantu"},
    "q_any": {"କ'ଣ", "କଣ", "କାହିଁକି", "କେବେ", "କିଏ", "କିପରି", "କେମିତି", "କେଉଁଠି", "କେତେ", "kaahinki", "kebe", "kie", "kemiti", "keunthi", "kete"},
    "q_verbs": {"କରିବେ", "ଆସିବେ", "karibe", "aasibe"},
    "bot": {"ରୋବଟ୍", "ରୋବଟ", "ମେସିନ୍"},
    "who": {"କିଏ"},
    "purpose": {"କାହିଁକି", "kaahinki"},
    "safety": {"ଠକେଇ", "ଜାଲିଆତି", "thakei"},
    "again": {"କାଲି", "ପୁଣି", "ପରେ", "puni"},
    "come": {"ଆସିବେ", "aasibe"},
    "time": {"ସମୟ", "ମିନିଟ୍", "ମିନିଟ"},
    "how_much": {"କେତେ", "kete"},
    "wait": {"ରୁହନ୍ତୁ", "ରହନ୍ତୁ", "ଅପେକ୍ଷା", "ଟିକେ", "ଟିକିଏ"},
    "slow": {"ଧୀରେ", "ଧୀରେ-ଧୀରେ", "dheere", "dhire"},
    "you": {"ଆପଣ", "ତୁମେ", "ତୁ", "aapana"},
    "lead_fillers": {"ମୋର", "ମୋ", "ନାମ", "ଠିକଣା"},
    "trail_fillers": {"ଅଟେ", "ଅଛି"},
    "loans": {"କଲ୍": "call", "କଲ": "call", "ଡିଟେଲ୍ସ": "details", "ଓକେ": "ok", "ୟେସ୍": "yes", "ନୋ": "no",
              "ମେସେଜ୍": "message", "କୋଡ୍": "code", "ଫ୍ରଡ୍": "fraud", "ଟାଇମ୍": "time", "ବ୍ୟାଙ୍କ": "bank",
              "ବିଜି": "busy", "ୱେଟ୍": "wait", "ସରି": "sorry", "ପ୍ଲିଜ୍": "please", "କଟ୍": "cut", "ଥ୍ୟାଙ୍କସ୍": "thanks",
              "ଫୋନ୍": "phone", "ଫୋନ": "phone", "ନମ୍ବର": "number", "ଡାଟା": "data", "ବ୍ରାଞ୍ଚ": "branch",
              "କଣ୍ଟିନ୍ୟୁ": "continue", "କେୱାଇସି": "kyc", "ହେଲୋ": "hello"},
    "angry": {"ରାଗ", "ବିରକ୍ତ", "ହଇରାଣ", "raaga", "birakta"},
    "worried": {"ଭୟ", "ଡର", "ଠକେଇ"},
    "confused": {"ବୁଝିଲି", "ବୁଝିପାରିଲି", "ବୁଝୁନି"},
    "confused_always": {"ଦ୍ୱନ୍ଦ"},
    "busy": {"ଶୀଘ୍ର", "ଜଲଦି", "ଗାଡ଼ି", "ଡ୍ରାଇଭିଂ", "ବ୍ୟସ୍ତ"},
    "sad": {"ହସ୍ପିଟାଲ", "ହସ୍ପିଟାଲରେ", "ଡାକ୍ତରଖାନା", "ଡାକ୍ତରଖାନାରେ", "ଅସୁସ୍ଥ", "ଦେହାନ୍ତ", "ଦୁର୍ଘଟଣା", "ଅପରେସନ୍"},
    "details": {"ବିବରଣୀ", "ତଥ୍ୟ", "bibarani"},
    "need": {"ଦରକାର", "ଲୋଡ଼ା", "darakaar"},
    "kyc_why": {"କାହିଁକି", "ଜରୁରୀ", "ବାଧ୍ୟତାମୂଳକ"},
    "happen": {"ହେବ", "heba"},
    "money": {"ଟଙ୍କା", "ଫି", "ଚାର୍ଜ", "ଶୁଳ୍କ", "ଖର୍ଚ୍ଚ", "tanka"},
    "fee": {"ଫି", "ଚାର୍ଜ", "ଶୁଳ୍କ"},
    "number": set(),
    "from_where": {"କେଉଁଠୁ", "କେଉଁଠାରୁ", "ପାଇଲେ", "କିପରି", "paile"},
    "branch": {"ଶାଖା", "ଅଫିସ୍"},
    "data": set(),
    "sms": set(),
    "not_come": {"ଆସିନି", "ଆସିନାହିଁ", "ପାଇନି", "aasini"},
    "thanks": {"ଧନ୍ୟବାଦ", "dhanyabaad", "dhanyabad"},
    "if": {"ଯଦି"},
}
# Romanised Odia numbers that Hindi spells differently ("tini", "chari" ...).
SCOPED = {
    "numbers": {"dui": 2, "tini": 3, "chari": 4, "pancha": 5, "chha": 6, "dasa": 10, "kodie": 20, "tirisi": 30},
}
HOW_ARE_YOU = [("କେମିତି", "ଅଛନ୍ତି"), ("କେମିତି", "ଅଛ"), ("kemiti", "achhanti")]
