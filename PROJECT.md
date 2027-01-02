# Building 3D आणि Web Demo: काय केले, पुढे काय करायचे

शेवटचा बदल: 27 डिसेंबर 2026

## थोडक्यात

- Ground (parking) + 7 मजले, प्रत्येक मजल्यावर 3 flats असलेल्या building चे 3D model तयार आहे.
- Flat 101 चे interior site video बघून बनवले आहे. Flat 102 चे design interior तयार आहे. Flat 103 चे interior 101 च्या finishing प्रमाणे बनवले आहे (kitchen L आकाराचे, मालकाच्या सांगण्यानुसार).
- Web demo चालतो: building फिरवणे, flat निवडणे, आणि flat 101, 102, 103 व पहिल्या मजल्याच्या lobby मध्ये 360° फिरणे, दिवसा आणि रात्री.
- Demo मध्ये 50 final photos आहेत, सगळे 4K (4096 px): 3 flats च्या प्रत्येकी 8 rooms आणि lobby, प्रत्येकी दिवसा व रात्री. ते याच machine वर render केले.

## आतापर्यंत काय आणि कसे केले

| # | काम | कसे केले | Files |
|---|---|---|---|
| 1 | Building model | Floor plan ची मापे Python script मध्ये टाकून Blender 4.5 LTS मध्ये. एक typical floor 7 वेळा वापरला आहे. Room sizes plan शी आपोआप तपासल्या जातात. | `building.py`, `building_v2.blend` |
| 2 | Exterior | Building च्या photos वरून रंग, balcony, खिडक्या आणि तपकिरी frames | `front.png`, `left_side.png`, `right_side.png` |
| 3 | Flat 102 interior | Poly Haven चे मोफत (CC0) furniture आणि textures, Cycles render | `interior.py`, `flat_102.blend`, `images/` |
| 4 | Flat 101 interior | 102 चा mirror, मग site video बघून tiles, दरवाजे, ceiling, खिडक्या बदलल्या. Kitchen furniture आणि बाकी furniture नमुना म्हणून जोडले. | `flat_101_actual.py`, `flat_101_actual.blend`, `images/101_actual/` (10 images) |
| 4b | Flat 103 interior | 101 चेच tiles, दरवाजे, ceiling (**अंदाज**: 103 चे finishing 101 सारखे). Kitchen platform खिडकीखाली आणि hall बाजूच्या bedroom च्या toilet च्या भिंतीला, L आकार. Staircase बाजूची भिंत plain. | `flat_103_actual.py`, `flat_103_actual.blend`, `images/103_actual/` (9 images) |
| 4c | Lobby | Lift, जिना आणि 101, 102, 103 चे दरवाजे. Size brochure प्रमाणे, finishing **अंदाजे**. | `lobby.py`, `lobby.blend`, `images/lobby/` |
| 5 | Web demo | Three.js. Building GLB format मध्ये (सुमारे 0.5 MB), rooms साठी 360° photos | `web/`, `web_export.py`, `start_demo.bat` |
| 6 | एकच file | `web/` मधले सगळे एका HTML मध्ये. Server किंवा internet लागत नाही. | `make_single.py`, `building_demo.html`, `building_demo.zip` |
| 7 | परिसर | शेजारची घरे, झाडे, डांबरी रस्ता, footpath. जागा आणि उंची photos व satellite वरून **अंदाजे**. तोच परिसर rooms च्या खिडकीबाहेर दिसतो. | `web/app.js`, `outside/` |
| 8 | Cars आणि bikes | स्वतः बनवलेले models, कोणत्याही company चे नाहीत | `vehicles.py`, `web/vehicles.glb` |
| 9 | Demo मधल्या सोयी | सूर्यप्रकाश (सकाळ ते रात्र), parking, Hide button, floor plan चा map, building वर focus | `web/` |
| 11 | Location map | वर उजवीकडे location चे बटण. खरे रस्ते आणि जवळच्या 3 ठिकाणांपासूनचा (Hotel Jatra, Bali Mandir, Amrutdham) गाडीचा मार्ग (OpenStreetMap; नकाशावरचे श्रेय काढू नका). Google Maps चे बटण user च्या current location पासून building चे directions उघडते. | `location_map.py`, `web/map.json` |
| 12 | उघडताना animation, खिडक्यांच्या काचा | Page उघडल्यावर आधी parking, मग मजला 1 ते 7, terrace आणि शेवटी गाड्या. काचेत आकाश व परिसराचे (अंदाजे) reflection, मागे पडदे; toilet ची काच धूसर. | `web/app.js` (`startRise`, `park`, `realGlass`) |
| 13 | Flat मध्ये उडत जाणे, camera view, रात्रीचे दिवे | "Inside" दाबल्यावर camera निवडलेल्या flat च्या hall पर्यंत जातो (पुन्हा दाबले की लगेच आत). वर उजवीकडच्या camera बटणाने building भोवती फेरी; view ला हात लावला की थांबते. Zoom केल्यावर camera निवडलेल्या मजल्याकडे जातो. संध्याकाळी दिवे एक एक करून लागतात. | `web/app.js` (`enter`, `drone`, `setLights`) |
| 14 | रस्त्यावरचे दिवे | विजेच्या खांबांवर दिवे; उजेड फक्त रस्त्यावर, building वर नाही. रात्री मधूनच एखादा दिवा लुकलुकतो किंवा काही सेकंद बंद पडतो. | `web/app.js` (`street`, `streetLight`) |
| 10 | Render kit | दुसऱ्या machine वर 4K photos बनवण्यासाठी. Textures आत pack केल्या आहेत. | `render_kit/` |
| 11 | Flat 101 मध्ये 3D चालणे, भिंतींचे रंग | 360° photos तसेच आहेत; tour मधल्या "Walk in 3D" बटणाने वेगळे page उघडते. चालणे (keyboard, phone वर गोल बटण, किंवा जमिनीवर click), दिवस/रात्र, एका किंवा सगळ्या rooms च्या भिंतींचा रंग (निवड त्या device वर राहते). उजेड Blender मधून bake केलेला, त्यामुळे रंग बदलल्यावर परत render लागत नाही. एकाच file च्या demo मध्ये हे नाही. | `web/walk.html`, `web/walk.js`, `web/walk/`, `walk_export.py` |

Flat 101 चे 8 view: hall, kitchen, passage, bedroom 1, balcony, bedroom 2, attached toilet, common toilet.

## पुढे काय करायचे

### 1. 4K photos (झाले)

परत render करायचे असल्यास खालच्या commands वापरा. एका photo ला साधारण 11 मिनिटे, सगळ्या 50 ना साडेनऊ तास लागतात (graphics card नसलेल्या PC वर).

### 2. Final demo तपासणे

- [x] सगळे 50 photos तपासले
- [ ] दुसऱ्या PC वर `building_demo.html` उघडते का
- [ ] खऱ्या phone वर चालते का (आतापर्यंत फक्त phone च्या आकारात तपासले आहे)

### 3. पूर्ण website साठी बाकी काम

- [x] Flat 103 चे realistic interior
- [x] Flat 102 ला 101 चेच खरे finishing दिले: `flat_102_actual.blend` (`flat_101_actual.py -- --flat 102`)
- [x] 102 आणि 103 चे 360° tour demo मध्ये जोडले (`web/pano/102/`, `web/pano/103/`)
- [x] Balcony बाहेरचा परिसर (अंदाजे)
- [x] रात्री प्रत्येक balcony मध्ये light (फक्त 3D view मध्ये)
- [x] Building आणि परिसर final झाल्यावर सर्व 360° photos एकदाच render केले
- [ ] Hosting आणि domain

### 4. Admin side (नंतर करायचे)

Code न बदलता admin page वरून बदलता येतील अशा गोष्टी. सध्या यातले काहीही बनवलेले नाही.

| Feature | Customer ला काय दिसेल | Admin काय बदलू शकेल |
|---|---|---|
| WhatsApp आणि Call button | निवडलेल्या flat च्या नावासह तयार message | Number, message चा मजकूर, button चालू / बंद |
| Flat ची स्थिती | Available / Booked / Sold चा रंग, buttons वर आणि building वर | प्रत्येक flat ची स्थिती |
| नाव आणि logo | Page चे title, map वरचे नाव, link share केल्यावर दिसणारा photo | नाव, logo, share चा photo, MahaRERA number |
| Flat ची माहिती | Carpet area, room sizes, किंमत (दाखवायची असल्यास), floor plan PDF | सर्व माहिती, PDF, किंमत दाखवायची की नाही |
| भाषा | Marathi / English button | दोन्ही भाषांतला मजकूर, सुरुवातीची भाषा |
| पहिल्यांदा येणाऱ्याला मदत | "फिरवा, zoom करा, flat निवडा" असा छोटा message, एकदाच | मजकूर, चालू / बंद |
| Location map | जवळची ठिकाणे | ठिकाणांची यादी. नवीन ठिकाणाचा रस्ता `location_map.py` ने परत काढावा लागतो |
| दृश्याच्या सोयी | उघडतानाचे animation, camera view, street lamps चे flicker | प्रत्येक सोय चालू / बंद |

यासाठी लागणाऱ्या गोष्टी:

- [ ] Admin login: फक्त परवानगी असलेल्या व्यक्तीसाठी
- [ ] माहिती साठवण्यासाठी database आणि backend. GitHub Pages फक्त तयार files दाखवते, त्यामुळे हा भाग वेगळ्या service वर लागेल. कोणती service, ते ठरवायचे आहे.
- [ ] Logo, photo आणि PDF upload करण्याची जागा
- [ ] Database बंद असला तरी building दिसत राहावी, म्हणून शेवटची माहिती website सोबत ठेवणे
- [ ] Password आणि keys GitHub वर टाकायचे नाहीत; repo public आहे

### 5. इतर features (नंतर करायचे)

- [ ] Auto tour: एक button दाबला की आपोआप building भोवती फेरी, flat मध्ये उडत जाणे, hall, kitchen, bedroom, balcony आणि परत बाहेर. Sales office च्या TV साठी. Camera view आणि उडत जाणे आधीच तयार आहे. **आधी हे करावे**
- [ ] Fullscreen button: TV किंवा projector साठी. **Auto tour सोबत करावे**
- [ ] Flat मध्ये ऊन कधी येते: सकाळी, दुपारी, संध्याकाळी कोणती खोली उजेडात असते ते दाखवणे (सूर्याची खरी दिशा आधीच वापरली आहे)
- [ ] Flat compare: 101, 102, 103 शेजारी शेजारी (area, दिशा, balcony, खोल्यांची जागा)
- [ ] खोलीत मापे दाखवणे, उदा. "12 x 10 ft" (plan मधून)
- [ ] मजल्याप्रमाणे balcony चा view: सध्या सगळ्या मजल्यांना पहिल्या मजल्याचेच photos दिसतात. वेगळे render लागतील, एका photo ला साधारण 11 मिनिटे
- [ ] Website चा QR code, site वरच्या banner साठी
- [ ] Phone वर पहिल्यांदा उघडताना किती MB उतरते आणि किती वेळ लागतो ते मोजून कमी करणे
- [ ] किती लोक आले आणि कोणता flat जास्त पाहिला ते मोजणे: वेगळी service लागेल आणि customer ला त्याची माहिती द्यावी लागेल
- [ ] Share button: जो flat किंवा room पाहत आहोत त्याची direct link
- [ ] मजला उघडून दाखवणे: वरचे मजले उचलून आतला flat वरून पाहणे
- [ ] W, A, S, D ने चालत फिरण्याचा tour
- [ ] रस्त्यावर चालत्या गाड्या, हलणारी झाडे, पक्षी, पाऊस, आवाज (phone वर कमी किंवा बंद ठेवावे लागेल)
- [ ] Balcony चे रात्रीचे 3 photos परत render: रस्ता काळा दिसतो आणि street lamps दिसत नाहीत
- [ ] 102, 103 आणि lobby चे tiles, दरवाजे, railing: खरे photos मिळाल्यावर तसे करणे

### 6. ठरवायच्या गोष्टी

- शेवटचा मजला बाकी मजल्यांसारखाच आहे का? सध्या सगळे 7 सारखे धरले आहेत.
- Website कोणासाठी आहे: customers की फक्त दाखवण्यासाठी?
- आधीची website किंवा domain आहे का?
- नाव आणि contact number public दाखवायचे का? Builder ची परवानगी लागेल.
- MahaRERA number दाखवणे आवश्यक आहे का? Builder ला विचारायचे.

## लक्षात ठेवा

- Furniture **फक्त नमुना** आहे. Site video मधला flat रिकामा आहे.
- Room sizes plan प्रमाणे आहेत. खिडक्या, counter, मजल्याची उंची, भिंतीची जाडी आणि parking चे columns **अंदाजे** आहेत.
- Video मध्ये flat number दिसत नाही. खोल्यांच्या दिशेवरून तो 101 चा धरला आहे.
- `assets` folder हलवू नका, नाहीतर `.blend` files मधल्या textures दिसणार नाहीत. (`render_kit` ला त्याची गरज नाही; तो जुना kit आहे, म्हणून GitHub वर नाही.)

## उपयोगी commands

`building-3d` folder मधून चालवा. `blender` च्या जागी `blender.exe` चा पूर्ण path द्या.

| काम | Command |
|---|---|
| Demo चालवणे | `start_demo.bat` (Python लागतो) |
| एक HTML आणि ZIP परत बनवणे | `py make_single.py` |
| Flat 101 परत बनवणे | `blender -b --python flat_101_actual.py` |
| Building परत web साठी काढणे | `blender -b building_v2.blend --python web_export.py -- building` |
| 360° photos, बाहेरच्या परिसरासोबत | `blender -b flat_101_actual.blend --python outside/outside.py -- pano 4096 12 all` (एकच room: `all` च्या जागी `balcony`) |
| 3D चालण्याचे page परत बनवणे (flat 101 बदलल्यावर; bake ला एकूण 2 ते 3 तास) | क्रमाने 4 commands, `walk_export.py` च्या सुरुवातीला दिल्या आहेत (`scene`, `export`, `bake`, रात्रीसाठी `NIGHT=1` सोबत `bake`) |
| सगळे 50 photos, दिवस आणि रात्र (थांबल्यास तिथूनच पुढे चालू होते) | `py outside/render_all.py <blender.exe चा path> <log साठी folder>` |
| Location map परत बनवणे (internet लागतो) | `py location_map.py` |
| `web/app.js` मधला परिसर बदलल्यावर | `node outside/dump.mjs`, मग वरची command |
| Website (GitHub Pages) update करणे, commit केल्यावर | `git push origin main`, मग `git subtree push --prefix web origin gh-pages` |
| Cars आणि bikes परत बनवणे | `blender -b --factory-startup --python vehicles.py` |
| Furniture आणि textures परत download | `py fetch_assets.py` |
