"""
Catálogo ampliado de 59 estructuras gramaticales B2/C1/C2 con explicación clara
y 6 ejemplos variados por estructura (354 ejemplos curados en total).
"""

from __future__ import annotations

from typing import Any

B2_C1_GRAMMAR_CATALOG: dict[str, dict[str, Any]] = {
    "Time & Moment Relative Clause (The moment in which... / The point at which... / The day on which...)": {
        "explanation": "Pinpoints an exact turning point or instant by linking a time noun (moment, point, day, second) with 'in which / at which / on which' + subject + verb. Sounds sharper and more dramatic than plain 'when'.",
        "examples": (
            "The moment in which I realized the flight had been canceled, I sprinted to the customer service desk.",
            "That was the exact point at which the whole match flipped in their favor.",
            "I still remember the day on which we finally got the keys to our first place.",
            "The second in which she went silent told me everything I needed to know.",
            "There comes a stage at which repeating the same strategy stops making any sense.",
            "The night on which the blackout hit downtown turned into the strangest walk home of my life.",
        ),
    },
    "Formal Preposition + Which (in which / by which / through which / to which / for which)": {
        "explanation": "Places the preposition right before 'which' instead of at the end of the sentence, giving your English crisp precision for explanations, storytelling, and debates.",
        "examples": (
            "That was the documentary through which I first learned about deep-sea exploration.",
            "We need a fair system by which every player gets evaluated on the same criteria.",
            "He described a scenario in which nobody could tell who was telling the truth.",
            "There are very few causes for which I would wake up at four in the morning.",
            "She pointed out the exact clause to which the client had objected last week.",
            "Music became the outlet through which he processed all the stress of moving abroad.",
        ),
    },
    "It-Cleft Sentence (It was... that / It's... who...)": {
        "explanation": "Splits a sentence with 'It is/was + [focused element] + that/who...' to put a spotlight on one exact person, reason, or detail.",
        "examples": (
            "It was the goalkeeper's last-second save that kept them in the tournament.",
            "It's his calm tone under pressure that makes everyone listen to him.",
            "It wasn't the price that bothered me—it was how rude the salesperson acted.",
            "It was my brother who first got me hooked on sci-fi thrillers.",
            "It's usually the tiny hidden fees that ruin an otherwise great travel deal.",
            "It was right after that embarrassing loss that the entire squad started taking training seriously.",
        ),
    },
    "What-Cleft / Wh-Cleft (What really matters is... / What surprised me was...)": {
        "explanation": "Fronts a 'What...' clause as the subject so the real punchline lands dramatically after 'is / was'.",
        "examples": (
            "What really surprised me was how fast the rumor spread across the whole city.",
            "What bothers most fans is seeing a referee ignore an obvious foul.",
            "What I need right now is a straight answer, not another excuse.",
            "What made that movie unforgettable was its completely unexpected ending.",
            "What most beginners underestimate is how much sleep affects memory.",
            "What threw everyone off was how casually he announced his resignation.",
        ),
    },
    "All-Cleft Emphasis (All I wanted was... / All that matters is...)": {
        "explanation": "Uses 'All (that) + clause + is/was...' to emphasize 'the only thing', often expressing simplicity, relief, or frustration.",
        "examples": (
            "All I asked for was a quick heads-up before they changed the plan.",
            "All that matters in a penalty shootout is keeping your nerves under control.",
            "All she wanted was a quiet seat by the window after a twelve-hour flight.",
            "All it took was one tiny bug in the code to crash the entire checkout page.",
            "All you have to do is scan the QR code at the gate and walk straight in.",
            "All I remember from that concert is the floor literally vibrating during the encore.",
        ),
    },
    "Noun-Head Cleft (The thing that threw me off was... / The reason I left was...)": {
        "explanation": "Uses 'The thing / The reason / The place / The person + clause + is/was...' to zoom in smoothly on one key point in conversation.",
        "examples": (
            "The thing that caught everyone off guard was how effortlessly she solved the riddle.",
            "The reason we turned back early was the storm rolling over the mountain pass.",
            "The one detail I still can't get over is that he never apologized.",
            "The place where this team really struggles is defending set pieces.",
            "The person who deserves the real credit is the editor who cut forty minutes of filler.",
            "The part I enjoyed most was debating the ending with friends on the walk out.",
        ),
    },
    "Second Conditional (If + Past Simple, would / could + base verb)": {
        "explanation": "Talks about imaginary, unlikely, or hypothetical present/future situations using Past Simple in the 'if' clause and 'would/could/might' in the result.",
        "examples": (
            "If I won two free tickets anywhere on earth, I would fly straight to Tokyo.",
            "If they fixed the audio mix, this game could easily win awards.",
            "If you saw how crowded that station gets at rush hour, you wouldn't complain about traffic.",
            "If we had a little more budget, we could hire an actual sound designer.",
            "If people stopped buying into fake hype, companies would build better products.",
            "If I knew how to speak Japanese, I'd spend three months exploring small coastal towns.",
        ),
    },
    "Third Conditional (If + Past Perfect, would have + V3)": {
        "explanation": "Imagines how a past event would have turned out differently ('had + V3' in the condition, 'would/could have + V3' in the imagined past result).",
        "examples": (
            "If the striker had squared the ball, they would have scored an easy tap-in.",
            "If I had checked the reviews first, I wouldn't have wasted money on that gadget.",
            "If she had left five minutes later, she would have missed the last ferry.",
            "If we hadn't backed up the drive, we would have lost three months of footage.",
            "If he had listened to his gut, he never would have trusted that sketchy landlord.",
            "If the rain hadn't cooled the track down, the race would have ended completely differently.",
        ),
    },
    "Mixed Conditional (If + Past Perfect, would + base verb now)": {
        "explanation": "Connects an unreal past choice ('If + had + V3') directly to a present consequence ('would + base verb right now').",
        "examples": (
            "If I had taken that scholarship abroad, I would probably be living in Berlin now.",
            "If he hadn't ignored the warning light, his engine wouldn't be smoking today.",
            "If they had signed a proper defender in January, they would be leading the league right now.",
            "If I had gone to bed on time, I wouldn't be running on pure adrenaline right now.",
            "If we had bought concert tickets on day one, we wouldn't be paying triple on resale sites.",
            "If she hadn't practiced public speaking in college, she wouldn't feel this relaxed on stage today.",
        ),
    },
    "Inverted Conditional without 'If' (Had I known..., ... / Were it not for..., ...)": {
        "explanation": "Drops 'if' and flips the auxiliary to the front ('Had I...', 'Were it not for...') for crisp, high-level conditional style.",
        "examples": (
            "Had I known the stadium gates closed early, I would have arrived an hour ahead.",
            "Were it not for a passing stranger, we never would have found the trailhead.",
            "Had they listened to the engineers, the launch wouldn't have failed live on air.",
            "Were I in your shoes, I'd negotiate the terms before signing anything.",
            "Had she double-checked the attachment, that entire mix-up wouldn't have happened.",
            "Were it not for that lucky deflection, the match would have gone to extra time.",
        ),
    },
    "Hypothetical 'Were to' Conditional (If we were to..., ... / Were they to...)": {
        "explanation": "Adds 'were to + base verb' to make a future hypothetical sound more tentative, speculative, or strategic.",
        "examples": (
            "If we were to switch platforms overnight, half our users would get confused.",
            "Were the coach to bench the captain tonight, the press conference would explode.",
            "If you were to ask ten people on the street, you'd get ten different answers.",
            "Were the volcano to erupt again, flights across the region would halt immediately.",
            "If they were to release a director's cut, fans would line up all over again.",
            "Were I to start learning coding from scratch today, I'd build real projects immediately.",
        ),
    },
    "Formal First-Conditional Inversion (Should you need..., ... / Should anything go wrong, ...)": {
        "explanation": "Replaces 'If you should...' with 'Should + subject + base verb' for polite, polished contingencies and warnings.",
        "examples": (
            "Should anything go wrong at customs, call this number right away.",
            "Should you change your mind before Friday, your spot is still open.",
            "Should the weather turn ugly halfway up the ridge, we'll head straight back.",
            "Should they decide to reopen the investigation, new witnesses will come forward.",
            "Should your connecting flight get delayed, the airline has to cover a hotel voucher.",
            "Should you run into any glitches during setup, restart the router before panicking.",
        ),
    },
    "Concessive Clause (Despite + -ing / In spite of + noun / Even though...)": {
        "explanation": "Shows contrast without using 'but': 'despite / in spite of' take a noun or '-ing', while 'even though / although' take a full subject + verb clause.",
        "examples": (
            "Despite playing the entire second half with ten men, they still pulled off a draw.",
            "Even though the trailer looked cheesy, the actual thriller kept me on edge.",
            "In spite of the brutal jet lag, she nailed her keynote speech the next morning.",
            "Despite having zero experience in negotiations, he walked away with the best deal.",
            "Even though everyone warned him about the steep climb, he reached the summit first.",
            "In spite of the pouring rain, thousands of fans stayed outside the venue singing.",
        ),
    },
    "Strong Concession with 'Much as / Albeit' (Much as I enjoy..., ... / ..., albeit slowly)": {
        "explanation": "'Much as + clause' gracefully concedes one truth before contrasting it; 'albeit + adjective/phrase' adds a compact 'although it was...' caveat.",
        "examples": (
            "Much as I respect his ambition, that timeline is completely unrealistic.",
            "The team eventually turned the season around, albeit after two painful defeats.",
            "Much as I love classic cinema, a three-and-a-half-hour runtime tests my patience.",
            "He accepted the apology, albeit with a noticeably skeptical look.",
            "Much as I'd like to say yes, my schedule is completely maxed out this month.",
            "The app finally fixed its sync bug, albeit three updates later than promised.",
        ),
    },
    "Fronted Adjective / Adverb Concession (Strange as it may sound, ... / Hard though it was, ...)": {
        "explanation": "Moves the key adjective or adverb to the very start before 'as / though' to create punchy, dramatic contrast.",
        "examples": (
            "Strange as it may sound, losing that job turned out to be my biggest break.",
            "Hard though they tried to hide the leak, screenshots hit the internet within minutes.",
            "Exhausted as she was after the marathon, she stayed to cheer for the last runners.",
            "Expensive though that camera is, the low-light quality is unmatched.",
            "Crazy as it seems now, we drove across three states without a single GPS app.",
            "Fast though the striker ran, the defender read his move a split second earlier.",
        ),
    },
    "Even If vs Even Though Contrast (Even if + hypothetical / Even though + real fact)": {
        "explanation": "Use 'even though' for a fact that IS true, and 'even if' for a hypothetical condition that might happen and still won't change the outcome.",
        "examples": (
            "Even if they double the ticket price, fans will still sell out the derby.",
            "I wouldn't trust his alibi even if three people swore it was true.",
            "Even though he trained for only three weeks, he finished near the top.",
            "Even if the shortcut saves ten minutes, I'm not driving down that flooded road.",
            "Even though the restaurant looks tiny from outside, the kitchen is world-class.",
            "I'm going to finish this book tonight even if it keeps me up past two a.m.",
        ),
    },
    "Present Participle Clause (Realizing that..., ... / Feeling cornered, ...)": {
        "explanation": "Starts a sentence with verb-ing to show cause or simultaneous action cleanly; make sure the subject right after the comma is the one doing the '-ing' action!",
        "examples": (
            "Realizing the referee hadn't blown the whistle, the winger kept sprinting toward goal.",
            "Spotting a familiar face in the crowded terminal, I waved furiously.",
            "Knowing how unpredictable the weather gets up there, we packed thermal layers.",
            "Sensing that the argument was about to escalate, he smoothly changed the subject.",
            "Expecting another boring sequel, I walked into the theater with rock-bottom hopes.",
            "Hearing sirens echo down the avenue, everyone rushed over to the balcony.",
        ),
    },
    "Past Participle Clause (Shocked by the news, ... / Left with no choice, ...)": {
        "explanation": "Opens with a V3 (past participle) for a compact passive meaning ('Because he was shocked...', 'After it was built...')—super punchy for stories and news.",
        "examples": (
            "Blindsided by the sudden plot twist, the entire theater gasped at once.",
            "Left with no other exit, the detective bluffed his way past the guard.",
            "Built in the 1960s, the old stadium still shakes whenever the crowd chants.",
            "Convinced that the rumor was a trap, she refused to reply to the message.",
            "Pushed to the limit by back-to-back overtime games, the squad looked drained.",
            "Inspired by a five-minute street interview, he launched his own indie documentary.",
        ),
    },
    "Perfect Participle Clause (Having + V3, ...)": {
        "explanation": "Uses 'Having + V3' to show that one action finished completely BEFORE the main action—cleaner and smoother than repeating 'After I had...'.",
        "examples": (
            "Having watched the replay three times, the commentators finally agreed it was offside.",
            "Having already been scammed once online, he double-checked every single link.",
            "Having spent a decade coding in C++, she picked up Rust in a single week.",
            "Having lost his voice cheering at the concert, he could barely whisper the next day.",
            "Having survived two brutal winters in Chicago, a chilly breeze barely fazes me.",
            "Having saved for two straight years, they finally booked their dream trip to Patagonia.",
        ),
    },
    "Absolute 'With' Clause (With everyone watching, ... / With prices soaring, ...)": {
        "explanation": "Frames background tension or cause concisely using 'With + noun + -ing / V3 / adjective' without needing a full extra clause.",
        "examples": (
            "With thirty seconds left on the clock, nobody in the stadium dared to blink.",
            "With AI tools evolving every week, older tutorials feel outdated fast.",
            "With her battery sitting at two percent, she scrambled to screenshot the boarding pass.",
            "With everyone staring in total silence, he slowly opened the envelope.",
            "With rents climbing every single quarter, more friends are moving out of downtown.",
            "With the storm clouds closing in fast, the captain ordered everyone below deck.",
        ),
    },
    "Negative Inversion (Not only... but also / Rarely do we... / Seldom have I...)": {
        "explanation": "When a negative or limiting adverb starts the sentence ('Not only', 'Rarely', 'Seldom'), flip the auxiliary before the subject just like a question for bold emphasis.",
        "examples": (
            "Not only did she spot the flaw in the contract, but she also negotiated a better rate.",
            "Rarely have I seen a crowd turn from cheering to dead silence so fast.",
            "Seldom do you meet a stranger who speaks that honestly right off the bat.",
            "Not only was the sequel darker, but it also fixed every plot hole from the original.",
            "Rarely does a backup goalkeeper step in and steal the entire spotlight like that.",
            "Not only did they miss the deadline, they didn't even bother sending an update.",
        ),
    },
    "Time-Link Inversion (Hardly had... when... / No sooner had... than...)": {
        "explanation": "Captures two events happening back-to-back in a split second: pair 'Hardly/Scarcely had... when...' OR 'No sooner had... than...'.",
        "examples": (
            "Hardly had the referee blown the whistle when flares lit up the stands.",
            "No sooner had we unlocked the front door than the power went out across the block.",
            "Hardly had the update rolled out when users started reporting a hilarious glitch.",
            "No sooner had he finished boasting about his luck than his phone slipped into a puddle.",
            "Scarcely had the band played the opening chord when the crowd erupted.",
            "No sooner had she boarded the train than she realized her backpack was still on the bench.",
        ),
    },
    "Restrictive Inversion (Only after... did I... / Little did I know...)": {
        "explanation": "Builds suspense with a delayed realization: notice the inversion happens in the MAIN clause ('Only after [X] did I realize...'), not inside the first clause!",
        "examples": (
            "Only after checking the security footage did they spot how the thief got in.",
            "Little did we know that our five-minute detour would turn into a six-hour adventure.",
            "Only when the credits started rolling did I recognize the lead actor's voice.",
            "Little did he realize that his microphone had been unmuted the whole time.",
            "Only by living alone for a year did I learn how to manage a real budget.",
            "Little did the defending champions expect an amateur club to knock them out.",
        ),
    },
    "Not Until / Only Then Inversion (Not until... did... / Only then did...)": {
        "explanation": "Highlights the exact delayed trigger before something finally happened, flipping 'did / was / could' before the subject in the main clause.",
        "examples": (
            "Not until the plane touched down did I realize I'd left my passport on the seat.",
            "She read the message twice; only then did the hidden sarcasm sink in.",
            "Not until halftime did the coach finally switch to a back three.",
            "Only then did everyone understand why he had insisted on signing a contract.",
            "Not until the smoke cleared could rescuers see the scale of the damage.",
            "He lost his key card twice; only then did he bother buying a lanyard.",
        ),
    },
    "Never Before / Under No Circumstances Inversion (Never before have I... / Under no circumstances should...)": {
        "explanation": "Delivers unmistakable emphasis or a strict non-negotiable rule by inverting auxiliary + subject right after the opening phrase.",
        "examples": (
            "Never before have I witnessed a comeback like that in the final five minutes.",
            "Under no circumstances should you share a one-time security code over the phone.",
            "At no point did the suspect flinch during the entire interrogation.",
            "Never again will I book a connecting flight with a forty-minute layover.",
            "Under no circumstances would she agree to edit out the toughest scene.",
            "Nowhere else in the city will you find street tacos this good at midnight.",
        ),
    },
    "Inversion after 'So / Such' (So intense was... that... / Such was the chaos that...)": {
        "explanation": "Fronts 'So + adjective + be + subject' or 'Such + be + noun' before 'that...' to spotlight extreme intensity cinematically.",
        "examples": (
            "So loud was the roar in the arena that the commentators couldn't hear themselves.",
            "Such was the hype around the launch that the website crashed within ten seconds.",
            "So convincing was her bluff that even the veterans folded their cards.",
            "Such was the heat on the asphalt that you could literally see the air shimmer.",
            "So sudden was the market drop that traders froze in front of their screens.",
            "Such was his determination that he finished the climb with a sprained ankle.",
        ),
    },
    "Emphatic Auxiliary 'Do / Does / Did' (I did warn you... / It really does...)": {
        "explanation": "Inserts stressed 'do / does / did' before a base verb in positive statements to contradict doubt, insist on truth, or add emotional punch.",
        "examples": (
            "To be fair, I did warn you that the trail gets muddy after heavy rain.",
            "It really does take nerve to walk away from a deal that big.",
            "He may act casual, but he does care deeply about winning.",
            "She did apologize in the end, even if it took her three days.",
            "I don't watch much TV, though I do make an exception for live Champions League nights.",
            "Say what you want about the graphics, the soundtrack really does elevate every scene.",
        ),
    },
    "Subjunctive Mood (insist / suggest / recommend that someone + base verb)": {
        "explanation": "After verbs or adjectives of urgency/demand (insist, demand, suggest, vital, crucial), use the bare base verb (even with he/she/it: 'that he be', 'that she check').",
        "examples": (
            "The referee insisted that the wall move back another two yards.",
            "It is crucial that every witness tell the exact same timeline independently.",
            "Her lawyer recommended that she not comment publicly until the trial ends.",
            "He demanded that the airline reimburse the hotel cost on the spot.",
            "The doctor suggested that he stay off his knee for at least three weeks.",
            "It's essential that the backup server be tested before tomorrow's traffic spike.",
        ),
    },
    "Modal Deduction in the Past (must have / might have / couldn't have + V3)": {
        "explanation": "Draws logical conclusions about the past based on clues: 'must have' (almost certain), 'might/could have' (possible), 'couldn't/can't have' (impossible).",
        "examples": (
            "The back window is smashed from the inside—it couldn't have been a random break-in.",
            "She didn't reply all night; her phone must have died during the concert.",
            "They might have taken the coastal road instead of the highway to dodge the toll.",
            "You can't have finished a 600-page novel in one afternoon!",
            "He must have practiced that speech twenty times—he didn't stumble once.",
            "The keys could have slipped between the car seats when we stopped for gas.",
        ),
    },
    "Modals of Regret & Criticism (should have / ought to have / needn't have + V3)": {
        "explanation": "Evaluates past actions with hindsight: 'should/ought to have' (mistake/regret), 'shouldn't have' (bad move), 'needn't have' (did it, but it wasn't necessary).",
        "examples": (
            "We really should have locked in the hotel rate before the festival lineup dropped.",
            "He shouldn't have lashed out at the waiter over a kitchen delay.",
            "You needn't have brought a suit—half the guests showed up in sneakers.",
            "They ought to have tested the backup generator before storm season hit.",
            "I should have trusted my first answer instead of second-guessing myself on the quiz.",
            "She needn't have worried about the interview—they offered her the role on Friday.",
        ),
    },
    "Gerund after Preposition (Instead of + -ing / Without + -ing / By + -ing)": {
        "explanation": "In English, ANY verb right after a preposition (instead of, without, by, besides, before, after) MUST take the '-ing' form—never 'to + verb'!",
        "examples": (
            "Instead of panicking when the screen froze, she calmly switched to her backup slides.",
            "He managed to fix the leak without calling a single plumber.",
            "You can spot a fake listing fast just by reverse-searching the photos.",
            "Besides saving a fortune on rent, moving closer cut his commute in half.",
            "She walked straight past security without even realizing she'd forgotten her badge.",
            "Before jumping to conclusions, let's hear both sides of what actually went down.",
        ),
    },
    "Direct Contrast with 'Rather than' (Rather than + base verb / -ing)": {
        "explanation": "Contrasts a rejected choice with the preferred action cleanly at the start or middle of a sentence—followed by a bare infinitive or '-ing'.",
        "examples": (
            "Rather than sit around complaining about the referee, the team kept pressing.",
            "She decided to speak up honestly rather than let the tension fester for weeks.",
            "Rather than risking a sketchy download, I just paid for the official app.",
            "He chose to walk three miles in the drizzle rather than pay surge pricing.",
            "Rather than cramming the night before, she reviewed twenty minutes every morning.",
            "They rebuilt the module from scratch rather than patching ten-year-old spaghetti code.",
        ),
    },
    "Wish / If Only for Past Regret (I wish I had + V3 / If only we hadn't...)": {
        "explanation": "Expresses strong regret about something that already happened by shifting the verb to Past Perfect ('had / hadn't + V3').",
        "examples": (
            "I wish I had recorded his reaction when the surprise guests walked in.",
            "If only we hadn't sold those concert tickets two days before the weather cleared up!",
            "She wishes she had trusted her gut feeling during the very first interview.",
            "If only the defender had cleared the ball instead of trying to dribble in the box.",
            "I wish I'd learned basic car maintenance before buying a fifteen-year-old hatchback.",
            "If only he had read the cancellation policy before clicking confirm.",
        ),
    },
    "Wish / If Only for Annoying Habits (I wish people would... / If only he wouldn't...)": {
        "explanation": "Uses 'wish / if only + someone + would / wouldn't' to complain about another person's irritating behavior or beg for something to change.",
        "examples": (
            "I wish people would stop filming entire concerts with their flash turned on.",
            "If only my friend wouldn't leave every group message on read for three days!",
            "I wish airlines would just include seat selection in the ticket price upfront.",
            "If only the neighbors would warn us before drilling into the wall at seven a.m.",
            "I wish streaming platforms wouldn't cancel great shows right after a cliffhanger.",
            "If only drivers would actually use their turn signals in a roundabout!",
        ),
    },
    "Unreal Past with 'It's (high) time' (It's high time we + Past Simple)": {
        "explanation": "Uses Past Simple after 'It's (high/about) time + subject' to say something is overdue right now—NOT past time, despite the past-tense verb!",
        "examples": (
            "It's high time the league introduced automated offside checks across every stadium.",
            "It's about time you replaced that cracked charger before it sparks.",
            "It's high time we stopped pretending that shortcut actually saves time.",
            "Honestly, it's high time he owned up to what happened instead of blaming luck.",
            "It's about time I cleaned out ten thousand random screenshots from my phone.",
            "It's high time airlines faced real fines whenever they overbook flights.",
        ),
    },
    "Preference with 'Would rather / Would sooner' (I'd rather you didn't... / I'd rather have + V3)": {
        "explanation": "Same subject ➔ base verb ('I'd rather wait') or 'have + V3' for past; DIFFERENT subject ➔ Past Simple ('I'd rather you didn't tell anyone').",
        "examples": (
            "I'd rather you didn't spoil the final episode until I've had a chance to watch it.",
            "Honestly, I'd sooner sleep in an airport chair than pay four hundred bucks for six hours.",
            "I'd rather have lost fairly than won on a blatant dive.",
            "She'd rather we sorted this out face-to-face than over endless text threads.",
            "I'd rather take the slow scenic train than deal with security lines at the airport.",
            "He'd sooner admit defeat than ask his rival for a favor.",
        ),
    },
    "Result Clause (So + adj + that... / Such a + noun + that...)": {
        "explanation": "Links extreme cause to consequence: use 'so + adjective/adverb + that', and 'such + (a/an) + adjective + noun + that'.",
        "examples": (
            "The thriller was so gripping that I forgot my dinner was still in the oven.",
            "It was such a chaotic ending that even the referees needed five minutes to sort it out.",
            "He spoke so casually about the danger that nobody realized how close it had been.",
            "They offered such a ridiculous discount that I immediately suspected a scam.",
            "The crowd cheered so loudly that my smartwatch flashed a noise warning.",
            "She gave such a razor-sharp rebuttal that her opponent went completely blank.",
        ),
    },
    "Passive Reporting Verbs (is said to / is believed to have + V3 / seems to have + V3)": {
        "explanation": "Reports rumors, news, or educated guesses smoothly without naming the source—use 'to + verb' for present/general facts and 'to have + V3' for past events.",
        "examples": (
            "That hidden alley restaurant is said to serve the best ramen in town.",
            "The hackers are believed to have breached the server weeks before anyone noticed.",
            "The star striker is rumored to be negotiating a surprise transfer this summer.",
            "The ancient manuscript is thought to have vanished sometime during the 1940s.",
            "The new battery prototype is expected to cut charging times in half.",
            "That abandoned hilltop hotel is alleged to have inspired two famous horror films.",
        ),
    },
    "Passive Gerund & Passive Infinitive (avoid being caught / deserve to be heard)": {
        "explanation": "Combines passive voice with '-ing' ('being + V3') or 'to' ('to be + V3') when the subject receives the action instead of doing it.",
        "examples": (
            "Nobody enjoys being interrupted right in the middle of making an important point.",
            "After carrying the whole project, she definitely deserves to be credited publicly.",
            "The cat slipped under the fence to avoid being spotted by the neighborhood dog.",
            "He hates being talked down to just because he's the youngest person in the room.",
            "That kind of sloppy error needs to be caught before the app reaches real users.",
            "She refused to be pressured into signing a contract she hadn't read.",
        ),
    },
    "Perfect Infinitive (seems to have + V3 / would love to have + V3 / glad to have + V3)": {
        "explanation": "Uses 'to have + V3' after verbs or adjectives (seem, claim, pretend, glad, lucky, would love) to refer clearly to a completed earlier action.",
        "examples": (
            "He seems to have completely forgotten the promise he made last Tuesday.",
            "I would love to have seen their faces when the underdog scored the winner.",
            "She's lucky to have caught that wiring fault before moving into the house.",
            "The witness claimed to have heard footsteps on the roof around midnight.",
            "I'm glad to have finished that tough certification before the rules changed.",
            "He pretended not to have noticed the awkward silence at the dinner table.",
        ),
    },
    "Causative 'Have / Get something done' (had it fixed / got my phone repaired)": {
        "explanation": "Shows you arranged for someone else to do a service for you (or suffered an unwanted mishap!) using 'have/get + object + V3'.",
        "examples": (
            "I finally got my cracked screen replaced before the glass started cutting my thumb.",
            "He had his passport stolen on the metro two hours before his return flight.",
            "We need to get the brakes checked before driving down those steep mountain roads.",
            "She had the entire jacket tailored so it actually fit her shoulders.",
            "They got the old living-room floor sanded and varnished in a single weekend.",
            "If you park near that construction zone, you might end up getting your car towed.",
        ),
    },
    "Non-Defining Relative Clause with 'which' (..., which completely changed my mind)": {
        "explanation": "Adds a comma + 'which' to comment on the ENTIRE previous clause (not just one noun)—never use 'that' after the comma!",
        "examples": (
            "He admitted his mistake right away, which earned him instant respect from the team.",
            "The flight got rerouted through Madrid, which actually gave us time to grab tapas.",
            "The update removed the offline mode, which drove longtime subscribers crazy.",
            "She stayed completely calm during the blackout, which kept everyone else from panicking.",
            "They scored two minutes into kickoff, which completely shattered our defensive plan.",
            "He forgot to hit record during the whole interview, which was a total nightmare.",
        ),
    },
    "Relative Clause with Preposition (the reason why / the extent to which / the way in which)": {
        "explanation": "Connects abstract nouns (extent, degree, way, manner, reason) smoothly into analytical C1 thoughts.",
        "examples": (
            "Few people realize the extent to which sleep debt wrecks your judgment.",
            "The way in which the director built tension without a single explosion was brilliant.",
            "I was shocked by the degree to which one bad call swung the whole stadium's mood.",
            "That's the exact reason why I always read the fine print before clicking agree.",
            "It's wild to see the speed at which rumors mutate online within an hour.",
            "She admired the grace with which he handled a brutally unfair question.",
        ),
    },
    "Double Comparative (The more..., the more... / The sooner..., the better...)": {
        "explanation": "Shows cause-and-effect scaling: 'The + comparative..., the + comparative...'—tight, punchy, and ultra-natural in both speech and writing.",
        "examples": (
            "The longer you put off an awkward conversation, the harder it gets to start.",
            "The faster the plot moves, the less you notice the tiny logic gaps.",
            "The more aggressively they pressed high up the pitch, the more space opened behind them.",
            "The sooner we settle this bill, the sooner we can beat the rush outside.",
            "The deeper the detective dug into the records, the fishier the timeline looked.",
            "The less you obsess over perfection, the faster your spoken fluency actually grows.",
        ),
    },
    "Proportional Escalation ('All the more ... because / for')": {
        "explanation": "Intensifies an adjective with 'all the more + adj' to explain why a specific reason makes something even stronger or more striking.",
        "examples": (
            "Her victory was all the more impressive because she had recovered from surgery just months earlier.",
            "His silence felt all the more suspicious once the missing emails surfaced.",
            "The reunion was all the sweeter after three years of living on opposite continents.",
            "That mistake is all the harder to forgive when three people warned him beforehand.",
            "The plot twist hits all the harder on a second watch once you spot the early clues.",
            "Winning away from home feels all the better when the rival fans spend ninety minutes booing.",
        ),
    },
    "Future Perfect (By next month, I will have + V3)": {
        "explanation": "Looks BACK from a future deadline ('By Friday / By the time...') to an action that will already be finished using 'will have + V3'.",
        "examples": (
            "By the time we reach the border, we will have driven nearly seven hundred kilometers.",
            "By the end of this season, she will have broken every club scoring record.",
            "If we don't hurry, they will have sold out of the early-bird passes by noon.",
            "By next April, I will have been learning guitar for two full years.",
            "By the time the patch ships, half the players will have already moved on to another game.",
            "By midnight tonight, we will have walked over thirty thousand steps across the city.",
        ),
    },
    "Future Continuous (This time tomorrow, I'll be + -ing)": {
        "explanation": "Pictures an action actively in progress at a specific future moment ('will be + -ing') or states a natural scheduled course of events.",
        "examples": (
            "This time tomorrow, we'll be landing in Buenos Aires with zero plans.",
            "Don't bother texting him at nine—he'll be glued to the Champions League semifinal.",
            "A year from now, everyone will be wondering how we ever worked without these tools.",
            "I'll be passing right by your neighborhood later if you want me to drop off the keys.",
            "This time next month, the whole city will be buzzing for the film festival.",
            "In five minutes, we'll be stepping onto the stage in front of five hundred people.",
        ),
    },
    "Future in the Past (was going to / was about to / would later realize)": {
        "explanation": "Tells a past story while looking ahead to what was planned, seconds away from happening, or destined to happen later.",
        "examples": (
            "I was just about to hit send when I spotted an embarrassing typo in the first line.",
            "We were going to take the ferry, but massive waves shut down the harbor.",
            "He laughed off the warning, unaware that it would later save his career.",
            "They were supposed to launch in June, yet the bug pushed everything into autumn.",
            "She was about to walk out of the shop when the exact vinyl she wanted caught her eye.",
            "Little did they guess that a tiny garage prototype would later transform the entire industry.",
        ),
    },
    "Expectation vs Reality ('was supposed to / wasn't meant to')": {
        "explanation": "Contrasts what was planned, expected, or intended against what actually unfolded—super frequent in real spoken English.",
        "examples": (
            "That shortcut was supposed to save twenty minutes, not trap us behind a parade.",
            "You weren't meant to see the gift until Saturday, so act surprised!",
            "The new firmware was supposed to improve battery life, yet my phone drains faster now.",
            "It was meant to be a quick fifteen-minute chat, and we ended up talking for three hours.",
            "The thriller was supposed to be scary, but the bad CGI made everyone laugh.",
            "He was supposed to cover the late shift, yet he vanished right before six.",
        ),
    },
    "Past Perfect Continuous (had been + -ing before something happened)": {
        "explanation": "Emphasizes how LONG an activity had been going on (or the visible effort/exhaustion it caused) right before a past event interrupted it.",
        "examples": (
            "They had been negotiating behind closed doors for months before the merger leaked.",
            "My hands were shaking because I had been climbing in freezing wind for two hours.",
            "He had been ignoring the strange noise under the hood until the belt finally snapped.",
            "We had been waiting outside the venue in pouring rain when the doors finally opened.",
            "She had been training for that qualifier all year before a freak ankle twist hit.",
            "The detective realized someone had been tampering with the files for weeks.",
        ),
    },
    "Habits & Adaptation (used to + verb / be used to + -ing / get used to + -ing)": {
        "explanation": "Keep the 3 distinct: 'used to + base verb' (past habit now over), 'be used to + noun/-ing' (already comfortable with it), 'get used to + noun/-ing' (process of adapting).",
        "examples": (
            "I used to hate spicy food, but after living in Mexico I'm totally used to eating habanero.",
            "It took me almost a month to get used to waking up before sunrise.",
            "She's used to handling hostile questions on live TV without blinking.",
            "We used to memorize ten phone numbers by heart—now I barely know my own.",
            "I still can't get used to paying with my watch instead of pulling out a wallet.",
            "After years of remote work, he isn't used to sitting in rush-hour traffic anymore.",
        ),
    },
    "Hypothetical Comparison (as if / as though + Past Simple or Past Perfect)": {
        "explanation": "Describes how someone acts in an unreal/exaggerated way: use Past Simple for an unreal present comparison, and Past Perfect ('had + V3') for an unreal past comparison.",
        "examples": (
            "He walked into the VIP lounge as if he owned the entire building.",
            "She described the heist in such detail, as though she had been standing right there.",
            "He glared at me as if I had personally canceled his flight.",
            "They celebrated that friendly win as though they had just lifted the World Cup.",
            "The rookie played in that hostile stadium as if he had twenty years of experience.",
            "She shrugged off the near-miss as though nothing unusual had happened at all.",
        ),
    },
    "Conditional Connectors (Provided that / As long as / Unless / Supposing...)": {
        "explanation": "Upgrades plain 'if' with sharper conditions: 'provided that / as long as' (only if), 'unless' (except if), 'supposing' (imagine what if).",
        "examples": (
            "We can split the road trip, provided that we trade off driving every three hours.",
            "Supposing the flight gets delayed overnight—do you have a backup hotel in mind?",
            "I don't mind brutal feedback as long as it's actually constructive.",
            "They won't unlock the account unless you verify the original payment method.",
            "You can borrow my camera for the hike, provided that you keep it in the waterproof case.",
            "Supposing they actually offer you the transfer abroad—would you say yes on the spot?",
        ),
    },
    "Concessive 'No matter / Whatever / Whoever' (No matter how hard... / Whatever happens, ...)": {
        "explanation": "Says that an outcome stays unchanged across every possible degree, person, or situation ('No matter + wh-word' or 'Whatever/Whoever/Whenever').",
        "examples": (
            "No matter how carefully you plan a trip, something hilariously weird always happens.",
            "Whoever leaked that plot twist online deserves to lose their Wi-Fi for a month.",
            "No matter how badly they start a match, you can never count this squad out.",
            "Whatever excuses he invents tomorrow, I'm sticking to my boundary.",
            "No matter where she travels, she always hunts down the best local street market first.",
            "Whenever that song plays in a crowded bar, the entire room starts singing.",
        ),
    },
    "Whether ... or ... / Whether or not Clause": {
        "explanation": "Frames two alternatives or shows that a result holds true in BOTH cases—cleaner and more versatile than 'if' when followed by 'or not' or at the start of a sentence.",
        "examples": (
            "Whether you love or hate the director, you have to admit the cinematography is wild.",
            "We're shipping the fix tonight, whether or not the marketing deck is ready.",
            "I couldn't tell whether he was genuinely furious or just messing with us.",
            "Whether they play defensively or go all-out attack, the final ten minutes will be chaos.",
            "Whether it takes two weeks or two months, I'm not rushing this decision.",
            "She stayed completely professional, whether or not she agreed with the verdict.",
        ),
    },
    "Spoken Reason 'What with ... and ...' (What with the rain and the delays, ...)": {
        "explanation": "An authentic, super-native C1 spoken opener that bundles 2–3 combined causes together informally ('considering all of X and Y...').",
        "examples": (
            "What with the highway accident and the downpour, we arrived forty minutes late.",
            "What with moving apartments and switching jobs, I've barely had time to breathe.",
            "What with three starters injured and a hostile crowd, grabbing a point felt huge.",
            "What with hidden fees and surge pricing, the cheap ticket wasn't cheap at all.",
            "What with the late flight and losing my suitcase, I was completely wiped out.",
            "What with inflation and everyone splitting checks weirdly, eating out gets pricey fast.",
        ),
    },
    "Precaution & Purpose (in case / for fear of + -ing / lest)": {
        "explanation": "Explains preventive actions taken to avoid a bad outcome: 'in case + clause' (practical everyday precaution), 'for fear of + -ing' (avoiding risk), 'lest' (dramatic/formal).",
        "examples": (
            "I downloaded offline maps in case we lose signal deep in the canyon.",
            "She kept her voice down for fear of waking the entire hostel dorm.",
            "He didn't ask a single question for fear of looking out of his depth.",
            "Pack a spare power bank in case the terminal outlets are all taken.",
            "They stayed off social media all week for fear of running into spoilers.",
            "We wrote down the confirmation code on paper in case the app glitched at check-in.",
        ),
    },
    "Abstract Nominalization (The sudden realization that... / The sheer scale of...)": {
        "explanation": "Turns actions or qualities into crisp abstract noun phrases ('the sudden realization that...', 'the sheer absurdity of...') for punchy, authoritative C1 style.",
        "examples": (
            "The sheer intensity of the rivalry turned a routine match into pure theater.",
            "The sudden realization that he had been lied to wiped the smile off his face.",
            "The sheer convenience of tap-to-pay makes carrying cash feel prehistoric.",
            "The rapid rise of short-form video has shrunk everyone's attention span.",
            "The quiet confidence in her voice immediately calmed the whole room down.",
            "The sheer absurdity of waiting two hours for a five-minute form drove everyone mad.",
        ),
    },
    "Future Probability Expressions (be bound to / be likely to / be on the verge of + -ing)": {
        "explanation": "Grades future certainty naturally without repeating 'will probably': 'be bound to' (inevitable), 'be likely to' (probable), 'be on the verge of + -ing' (seconds away!).",
        "examples": (
            "With that kind of reckless spending, the startup is bound to run out of runway.",
            "He looked like he was on the verge of walking out of the interview mid-sentence.",
            "When two stubborn teams clash in a knockout game, tempers are bound to flare.",
            "The scientists say they are on the verge of cracking the battery bottleneck.",
            "Given how fast tickets are moving, the Saturday show is almost certain to sell out.",
            "If you skip warm-ups in freezing weather, you're likely to pull a muscle.",
        ),
    },
}

# Puentes determinísticos (prompt_cue, easy_starter) para sincronizar cada reto con la gramática sugerida
B2_C1_GRAMMAR_PROMPT_CUES: dict[str, tuple[str, str]] = {
    "Time & Moment Relative Clause (The moment in which... / The point at which... / The day on which...)": (
        "Ask about a single instant or turning point when something clicked or changed.",
        "The moment in which I realized..., ...",
    ),
    "Formal Preposition + Which (in which / by which / through which / to which / for which)": (
        "Ask them to describe a situation, method, or thing where the target term applies.",
        "A situation in which... / The way through which...",
    ),
    "It-Cleft Sentence (It was... that / It's... who...)": (
        "Ask them to highlight the ONE main reason, person, or detail behind something.",
        "It was [X] that... / It's [X] who...",
    ),
    "What-Cleft / Wh-Cleft (What really matters is... / What surprised me was...)": (
        "Ask what stood out, surprised them, or matters most in a simple situation.",
        "What really surprised me was... / What matters most is...",
    ),
    "All-Cleft Emphasis (All I wanted was... / All that matters is...)": (
        "Ask what the ONE simple thing they wanted or needed was.",
        "All I wanted was... / All it takes is...",
    ),
    "Noun-Head Cleft (The thing that threw me off was... / The reason I left was...)": (
        "Ask them to point out the single detail or reason behind a simple situation.",
        "The thing that surprised me was... / The reason I... was...",
    ),
    "Second Conditional (If + Past Simple, would / could + base verb)": (
        "Ask a quick 'What would you do if...?' hypothetical question.",
        "If I [past simple], I would...",
    ),
    "Third Conditional (If + Past Perfect, would have + V3)": (
        "Ask how a past situation would have ended differently if someone had acted another way.",
        "If I had..., I would have...",
    ),
    "Mixed Conditional (If + Past Perfect, would + base verb now)": (
        "Ask how one past decision would change things right now today.",
        "If I had..., I would [verb] right now.",
    ),
    "Inverted Conditional without 'If' (Had I known..., ... / Were it not for..., ...)": (
        "Ask what they would have done differently if they had known something earlier.",
        "Had I known..., I would have...",
    ),
    "Hypothetical 'Were to' Conditional (If we were to..., ... / Were they to...)": (
        "Ask what would happen if someone decided to make a bold change tomorrow.",
        "If they were to..., ... would...",
    ),
    "Formal First-Conditional Inversion (Should you need..., ... / Should anything go wrong, ...)": (
        "Ask them to give a quick contingency plan or 'just in case' tip.",
        "Should anything go wrong, ... / Should you ever..., ...",
    ),
    "Concessive Clause (Despite + -ing / In spite of + noun / Even though...)": (
        "Ask about something that happened anyway despite an obstacle or doubt.",
        "Despite + -ing, ... / Even though..., ...",
    ),
    "Strong Concession with 'Much as / Albeit' (Much as I enjoy..., ... / ..., albeit slowly)": (
        "Ask them to admit one good/true side of something before giving the 'but'.",
        "Much as I like..., ... / ..., albeit...",
    ),
    "Fronted Adjective / Adverb Concession (Strange as it may sound, ... / Hard though it was, ...)": (
        "Ask about something surprising or tough that still turned out a certain way.",
        "Strange as it may sound, ... / Hard though it was, ...",
    ),
    "Even If vs Even Though Contrast (Even if + hypothetical / Even though + real fact)": (
        "Ask whether their answer would change 'even if' a tough condition happened.",
        "Even if..., I would still... / Even though..., ...",
    ),
    "Present Participle Clause (Realizing that..., ... / Feeling cornered, ...)": (
        "Ask what someone did right after noticing or feeling something.",
        "Realizing that..., I... / Feeling..., ...",
    ),
    "Past Participle Clause (Shocked by the news, ... / Left with no choice, ...)": (
        "Ask how someone reacted after being surprised, pushed, or affected by something.",
        "Surprised by..., ... / Left with no choice, ...",
    ),
    "Perfect Participle Clause (Having + V3, ...)": (
        "Ask what someone did right after finishing or experiencing something earlier.",
        "Having already [V3], I...",
    ),
    "Absolute 'With' Clause (With everyone watching, ... / With prices soaring, ...)": (
        "Ask them to add one quick background detail (pressure, time, or trend) to their sentence.",
        "With [noun] + -ing, ...",
    ),
    "Negative Inversion (Not only... but also / Rarely do we... / Seldom have I...)": (
        "Ask for a strong double point ('not only X, but also Y') or something that rarely happens.",
        "Not only did..., but also... / Rarely do I...",
    ),
    "Time-Link Inversion (Hardly had... when... / No sooner had... than...)": (
        "Ask about two things that happened right back-to-back in a split second.",
        "No sooner had I [V3] than... / Hardly had... when...",
    ),
    "Restrictive Inversion (Only after... did I... / Little did I know...)": (
        "Ask about something you only realized afterwards (or didn't expect at the time).",
        "Only after... did I realize... / Little did I know...",
    ),
    "Not Until / Only Then Inversion (Not until... did... / Only then did...)": (
        "Ask about something that didn't click until a specific moment.",
        "Not until... did I... / Only then did...",
    ),
    "Never Before / Under No Circumstances Inversion (Never before have I... / Under no circumstances should...)": (
        "Ask for a strict personal rule ('never do X') or a first-ever experience.",
        "Never before have I... / Under no circumstances should you...",
    ),
    "Inversion after 'So / Such' (So intense was... that... / Such was the chaos that...)": (
        "Ask them to emphasize how extreme or intense a simple situation was.",
        "So [adj] was... that... / Such was the... that...",
    ),
    "Emphatic Auxiliary 'Do / Does / Did' (I did warn you... / It really does...)": (
        "Ask them to insist on a point or admit one thing that really IS true.",
        "I really did... / It really does...",
    ),
    "Subjunctive Mood (insist / suggest / recommend that someone + base verb)": (
        "Ask what they would insist, recommend, or suggest someone do in a simple situation.",
        "I suggest that he/she [base verb]... / It's crucial that...",
    ),
    "Modal Deduction in the Past (must have / might have / couldn't have + V3)": (
        "Ask them to guess what probably happened (or couldn't have happened) in a quick situation.",
        "He/She must have [V3]... / They couldn't have [V3]...",
    ),
    "Modals of Regret & Criticism (should have / ought to have / needn't have + V3)": (
        "Ask what someone should (or shouldn't) have done in hindsight.",
        "I should have [V3]... / You needn't have [V3]...",
    ),
    "Gerund after Preposition (Instead of + -ing / Without + -ing / By + -ing)": (
        "Ask what to do INSTEAD OF something else (or how to handle it WITHOUT doing X).",
        "Instead of + -ing, ... / Without + -ing, ...",
    ),
    "Direct Contrast with 'Rather than' (Rather than + base verb / -ing)": (
        "Ask which simple option they prefer RATHER THAN another option.",
        "Rather than [verb], I'd...",
    ),
    "Wish / If Only for Past Regret (I wish I had + V3 / If only we hadn't...)": (
        "Ask about a small past choice or mistake they wish had gone differently.",
        "I wish I had [V3]... / If only I hadn't [V3]...",
    ),
    "Wish / If Only for Annoying Habits (I wish people would... / If only he wouldn't...)": (
        "Ask about a common annoying habit they wish people would stop doing.",
        "I wish people would... / If only they wouldn't...",
    ),
    "Unreal Past with 'It's (high) time' (It's high time we + Past Simple)": (
        "Ask about something overdue that really needs to change right now.",
        "It's high time we [past simple]...",
    ),
    "Preference with 'Would rather / Would sooner' (I'd rather you didn't... / I'd rather have + V3)": (
        "Ask a quick 'Which would you rather...' preference question.",
        "I'd rather [verb] than... / I'd rather you didn't...",
    ),
    "Result Clause (So + adj + that... / Such a + noun + that...)": (
        "Ask how big an effect something had ('so [adj] that...').",
        "It was so [adj] that... / It was such a... that...",
    ),
    "Passive Reporting Verbs (is said to / is believed to have + V3 / seems to have + V3)": (
        "Ask what people say, assume, or rumor about a place, person, or situation.",
        "It's said to... / They seem to have [V3]...",
    ),
    "Passive Gerund & Passive Infinitive (avoid being caught / deserve to be heard)": (
        "Ask about something people hate having done to them—or deserve to receive.",
        "I hate being [V3]... / They deserve to be [V3]...",
    ),
    "Perfect Infinitive (seems to have + V3 / would love to have + V3 / glad to have + V3)": (
        "Ask about something someone seems to have done, or something you're glad to have done.",
        "He/She seems to have [V3]... / I'm glad to have [V3]...",
    ),
    "Causative 'Have / Get something done' (had it fixed / got my phone repaired)": (
        "Ask about a service they arranged (or something they got fixed/handled).",
        "I got my [thing] [V3]... / I had it [V3]...",
    ),
    "Non-Defining Relative Clause with 'which' (..., which completely changed my mind)": (
        "Ask them to state 1 simple event and add ', which...' to share its effect.",
        "..., which made me... / ..., which totally changed...",
    ),
    "Relative Clause with Preposition (the reason why / the extent to which / the way in which)": (
        "Ask about the way or extent to which something affects people.",
        "The way in which... / The extent to which...",
    ),
    "Double Comparative (The more..., the more... / The sooner..., the better...)": (
        "Ask how doing more (or less) of one thing affects the result.",
        "The more..., the more... / The sooner..., the better...",
    ),
    "Proportional Escalation ('All the more ... because / for')": (
        "Ask what makes a reaction, win, or mistake feel even bigger or stronger.",
        "It felt all the more [adj] because...",
    ),
    "Future Perfect (By next month, I will have + V3)": (
        "Ask what will already be finished by a simple deadline (next month, tonight, next year).",
        "By [deadline], I will have [V3]...",
    ),
    "Future Continuous (This time tomorrow, I'll be + -ing)": (
        "Ask what they picture themselves (or someone else) doing at a specific future moment.",
        "This time next week, I'll be + -ing...",
    ),
    "Future in the Past (was going to / was about to / would later realize)": (
        "Ask about something they were about to do right before plans changed.",
        "I was about to..., when... / I was going to..., but...",
    ),
    "Expectation vs Reality ('was supposed to / wasn't meant to')": (
        "Ask about something that didn't go the way it was supposed to.",
        "It was supposed to..., but...",
    ),
    "Past Perfect Continuous (had been + -ing before something happened)": (
        "Ask about something that had been going on for a while before something changed.",
        "I had been + -ing for... before...",
    ),
    "Habits & Adaptation (used to + verb / be used to + -ing / get used to + -ing)": (
        "Ask about an old habit or something it took time to get used to.",
        "I used to..., but now I'm used to + -ing...",
    ),
    "Hypothetical Comparison (as if / as though + Past Simple or Past Perfect)": (
        "Ask how someone acted in an exaggerated way ('as if...').",
        "He/She acted as if... / ..., as though...",
    ),
    "Conditional Connectors (Provided that / As long as / Unless / Supposing...)": (
        "Ask under what ONE condition they would agree to something.",
        "I'm fine with it as long as... / ... unless...",
    ),
    "Concessive 'No matter / Whatever / Whoever' (No matter how hard... / Whatever happens, ...)": (
        "Ask about something that stays true 'no matter how...' or 'whatever happens'.",
        "No matter how..., ... / Whatever happens, ...",
    ),
    "Whether ... or ... / Whether or not Clause": (
        "Ask about something that's true in BOTH cases ('whether A or B').",
        "Whether... or..., ... / ..., whether or not...",
    ),
    "Spoken Reason 'What with ... and ...' (What with the rain and the delays, ...)": (
        "Ask them to sum up 2 quick reasons why a day or situation went a certain way.",
        "What with [X] and [Y], ...",
    ),
    "Precaution & Purpose (in case / for fear of + -ing / lest)": (
        "Ask about one simple precaution people take 'in case' or 'for fear of' something.",
        "... in case... / ... for fear of + -ing",
    ),
    "Abstract Nominalization (The sudden realization that... / The sheer scale of...)": (
        "Ask them to start a quick observation with 'The sudden realization...' or 'The sheer...'.",
        "The sheer [noun] of... / The sudden realization that...",
    ),
    "Future Probability Expressions (be bound to / be likely to / be on the verge of + -ing)": (
        "Ask what is almost guaranteed ('bound to') or about to happen ('on the verge of').",
        "It's bound to... / I was on the verge of + -ing...",
    ),
}

# Explicaciones claras en español ("De qué trata") para cada una de las 59 estructuras
B2_C1_GRAMMAR_ES_EXPLANATIONS: dict[str, str] = {
    "Time & Moment Relative Clause (The moment in which... / The point at which... / The day on which...)": "Señala el instante o punto exacto en el que algo cambió o te diste cuenta de algo (equivale a 'el momento en el que...', 'el punto en que...', 'el día en que...').",
    "Formal Preposition + Which (in which / by which / through which / to which / for which)": "Conecta un sustantivo con una preposición + 'which' ('en el cual', 'por medio del cual', 'a través del cual') para sonar más preciso y elegante al explicar algo.",
    "It-Cleft Sentence (It was... that / It's... who...)": "Sirve para enfatizar exactamente a una persona, razón o detalle ('Fue [X] lo que...', 'Es [X] quien...').",
    "What-Cleft / Wh-Cleft (What really matters is... / What surprised me was...)": "Pone al principio 'Lo que...' para darle más impacto a la idea principal al final ('Lo que realmente me sorprendió fue...').",
    "All-Cleft Emphasis (All I wanted was... / All that matters is...)": "Sirve para decir 'Lo único que...' ('Lo único que quería era...', 'Lo único que importa es...').",
    "Noun-Head Cleft (The thing that threw me off was... / The reason I left was...)": "Enfoca la atención en un punto concreto usando 'Lo que / La razón por la que / El lugar donde... fue...'.",
    "Second Conditional (If + Past Simple, would / could + base verb)": "Habla de situaciones hipotéticas o poco probables en el presente o futuro ('Si tuviera..., haría / podría...').",
    "Third Conditional (If + Past Perfect, would have + V3)": "Imagina cómo habría terminado distinto algo que ya pasó y no se puede cambiar ('Si hubiera..., habría...').",
    "Mixed Conditional (If + Past Perfect, would + base verb now)": "Conecta una decisión del pasado con una consecuencia que vivirías hoy ('Si hubiera hecho [X], ahora estaría [Y]').",
    "Inverted Conditional without 'If' (Had I known..., ... / Were it not for..., ...)": "Es un condicional elegante que elimina el 'if' invirtiendo el verbo ('De haber sabido...', 'Si no fuera por...').",
    "Hypothetical 'Were to' Conditional (If we were to..., ... / Were they to...)": "Plantea un escenario futuro hipotético con más cautela o tono estratégico ('Si llegáramos a...', 'En caso de que decidieran...').",
    "Formal First-Conditional Inversion (Should you need..., ... / Should anything go wrong, ...)": "Reemplaza 'If' por 'Should' al inicio para dar avisos o planes de contingencia con tono pulido ('Si llegaras a necesitar...', 'Si algo saliera mal...').",
    "Concessive Clause (Despite + -ing / In spite of + noun / Even though...)": "Expresa contraste sin usar 'but': 'despite / in spite of' ('a pesar de') van con sustantivo o -ing; 'even though' ('aunque') va con frase completa.",
    "Strong Concession with 'Much as / Albeit' (Much as I enjoy..., ... / ..., albeit slowly)": "'Much as' significa 'por mucho que...' y 'albeit' significa 'aunque sea / si bien' para añadir un matiz breve y natural.",
    "Fronted Adjective / Adverb Concession (Strange as it may sound, ... / Hard though it was, ...)": "Pone el adjetivo o adverbio primero para darle fuerza al contraste ('Por extraño que parezca...', 'Por duro que fuera...').",
    "Even If vs Even Though Contrast (Even if + hypothetical / Even though + real fact)": "'Even though' habla de un hecho real ('aunque de verdad pasó'), mientras 'even if' habla de algo hipotético ('incluso si llegara a pasar').",
    "Present Participle Clause (Realizing that..., ... / Feeling cornered, ...)": "Empieza con un verbo en -ing para unir causa o acción simultánea en una sola frase ('Al darme cuenta de que...', 'Sintiéndome...').",
    "Past Participle Clause (Shocked by the news, ... / Left with no choice, ...)": "Empieza con un participio pasado (V3) para expresar estado o causa pasiva de forma directa ('Sorprendido por...', 'Sin otra opción...').",
    "Perfect Participle Clause (Having + V3, ...)": "Indica que una acción terminó antes que la siguiente ('Habiendo terminado...', 'Después de haber visto...').",
    "Absolute 'With' Clause (With everyone watching, ... / With prices soaring, ...)": "Añade una circunstancia o presión de fondo usando 'With + sustantivo + -ing/V3' ('Con todos mirando...', 'Con los precios subiendo...').",
    "Negative Inversion (Not only... but also / Rarely do we... / Seldom have I...)": "Al empezar con una expresión negativa o restrictiva ('No solo...', 'Rara vez...'), se invierte el auxiliar como en una pregunta para dar énfasis.",
    "Time-Link Inversion (Hardly had... when... / No sooner had... than...)": "Describe dos cosas que pasaron una pegada a la otra en cuestión de segundos ('Apenas había..., cuando...').",
    "Restrictive Inversion (Only after... did I... / Little did I know...)": "Destaca algo que solo descubriste después ('Solo después de... me di cuenta', 'Poco sabía yo que...').",
    "Not Until / Only Then Inversion (Not until... did... / Only then did...)": "Enfatiza que algo no ocurrió sino hasta un momento específico ('No fue sino hasta... que...', 'Solo entonces...').",
    "Never Before / Under No Circumstances Inversion (Never before have I... / Under no circumstances should...)": "Expresa énfasis fuerte o una regla estricta ('Nunca antes había...', 'Bajo ninguna circunstancia debes...').",
    "Inversion after 'So / Such' (So intense was... that... / Such was the chaos that...)": "Pone la intensidad al principio de la frase para sonar más expresivo ('Tan fuerte fue... que...', 'Tal era el caos que...').",
    "Emphatic Auxiliary 'Do / Does / Did' (I did warn you... / It really does...)": "Usa 'do/does/did' en frases afirmativas para recalcar que algo SÍ es verdad ('¡Sí te advertí!', 'De verdad sí hace la diferencia').",
    "Subjunctive Mood (insist / suggest / recommend that someone + base verb)": "Tras verbos de sugerencia o exigencia (insist, suggest, recommend, crucial), se usa el verbo en forma base sin 's' ('recomiendo que él revise').",
    "Modal Deduction in the Past (must have / might have / couldn't have + V3)": "Sirve para deducir qué pasó según las pistas ('debe haber...', 'puede que haya...', 'no pudo haber...').",
    "Modals of Regret & Criticism (should have / ought to have / needn't have + V3)": "Evalúa el pasado: 'should have' ('debí haber...'), 'shouldn't have' ('no debiste...') y 'needn't have' ('no hacía falta que...').",
    "Gerund after Preposition (Instead of + -ing / Without + -ing / By + -ing)": "En inglés, todo verbo que va justo después de una preposición ('en vez de', 'sin', 'al') siempre lleva -ing, nunca infinitivo con 'to'.",
    "Direct Contrast with 'Rather than' (Rather than + base verb / -ing)": "Compara lo que eliges frente a lo que rechazas ('En lugar de quedarme esperando, decidí...').",
    "Wish / If Only for Past Regret (I wish I had + V3 / If only we hadn't...)": "Expresa arrepentimiento por algo del pasado ('Ojalá hubiera...', 'Si tan solo no hubiéramos...').",
    "Wish / If Only for Annoying Habits (I wish people would... / If only he wouldn't...)": "Sirve para quejarte de una costumbre molesta de otra persona ('Ojalá la gente dejara de...', 'Si tan solo no hiciera...').",
    "Unreal Past with 'It's (high) time' (It's high time we + Past Simple)": "Dice que ya es hora de hacer algo que se viene posponiendo ('Ya va siendo hora de que cambiemos...'). Aunque usa verbo en pasado, habla del presente.",
    "Preference with 'Would rather / Would sooner' (I'd rather you didn't... / I'd rather have + V3)": "Expresa preferencia ('Preferiría que no...', 'Preferiría hacer X que Y', 'Preferiría haber...').",
    "Result Clause (So + adj + that... / Such a + noun + that...)": "Conecta una causa extrema con su resultado ('Estaba tan [X] que...', 'Fue un [Y] tan grande que...').",
    "Passive Reporting Verbs (is said to / is believed to have + V3 / seems to have + V3)": "Cuenta rumores, noticias o suposiciones sin decir quién lo dijo ('Se dice que...', 'Se cree que...', 'Parece haber...').",
    "Passive Gerund & Passive Infinitive (avoid being caught / deserve to be heard)": "Se usa cuando el sujeto recibe la acción en vez de hacerla ('evitar ser atrapado', 'merecer ser escuchado', 'odiar ser interrumpido').",
    "Perfect Infinitive (seems to have + V3 / would love to have + V3 / glad to have + V3)": "Combina 'to have + V3' para hablar de una acción ya completada ('parece haber olvidado', 'me habría encantado ver', 'me alegra haber...').",
    "Causative 'Have / Get something done' (had it fixed / got my phone repaired)": "Indica que mandaste a alguien más a hacer un servicio por ti ('mandé a arreglar mi celular') o que sufriste un percance ('me robaron el pasaporte').",
    "Non-Defining Relative Clause with 'which' (..., which completely changed my mind)": "Agrega ', which...' para comentar sobre TODA la oración anterior ('..., lo cual me hizo cambiar de opinión'). Nunca uses 'that' después de la coma.",
    "Relative Clause with Preposition (the reason why / the extent to which / the way in which)": "Conecta ideas abstractas con precisión ('la razón por la cual', 'hasta qué punto / la medida en que', 'la forma en la que').",
    "Double Comparative (The more..., the more... / The sooner..., the better...)": "Expresa relación proporcional ('Mientras más..., más...', 'Entre más pronto..., mejor...').",
    "Proportional Escalation ('All the more ... because / for')": "Intensifica un adjetivo para decir 'todavía más [X] porque...' ('Fue todavía más impresionante porque...').",
    "Future Perfect (By next month, I will have + V3)": "Habla de algo que YA estará terminado antes de una fecha futura ('Para el próximo mes, ya habré...').",
    "Future Continuous (This time tomorrow, I'll be + -ing)": "Describe una acción que estará ocurriendo en un momento exacto del futuro ('Mañana a esta hora estaré volando...').",
    "Future in the Past (was going to / was about to / would later realize)": "Cuenta desde el pasado algo que iba a pasar o estaba a punto de pasar ('Estaba a punto de enviar el mensaje cuando...').",
    "Expectation vs Reality ('was supposed to / wasn't meant to')": "Contrasta lo que se suponía que debía pasar contra lo que realmente pasó ('Se suponía que iba a ahorrar tiempo, pero...').",
    "Past Perfect Continuous (had been + -ing before something happened)": "Muestra cuánto tiempo llevaba pasando algo justo antes de que ocurriera otro evento ('Llevábamos esperando horas antes de que...').",
    "Habits & Adaptation (used to + verb / be used to + -ing / get used to + -ing)": "Distingue tres ideas: 'used to' (solía hacer), 'be used to' (ya estar acostumbrado a) y 'get used to' (acostumbrarse poco a poco a).",
    "Hypothetical Comparison (as if / as though + Past Simple or Past Perfect)": "Describe a alguien actuando de forma exagerada o irreal ('Actuaba como si fuera el dueño', 'Habló como si hubiera estado ahí').",
    "Conditional Connectors (Provided that / As long as / Unless / Supposing...)": "Mejora el 'if' básico: 'provided that / as long as' (siempre y cuando), 'unless' (a menos que), 'supposing' (suponiendo que).",
    "Concessive 'No matter / Whatever / Whoever' (No matter how hard... / Whatever happens, ...)": "Indica que el resultado no cambia sin importar qué ('No importa qué tan difícil...', 'Pase lo que pase...', 'Quien sea que...').",
    "Whether ... or ... / Whether or not Clause": "Plantea dos opciones o muestra que algo aplica en ambos casos ('Ya sea que... o...', '... sin importar si sí o no').",
    "Spoken Reason 'What with ... and ...' (What with the rain and the delays, ...)": "Expresión muy nativa y conversacional para sumar dos causas juntas ('Entre la lluvia y los retrasos, llegamos tarde').",
    "Precaution & Purpose (in case / for fear of + -ing / lest)": "Explica una precaución para evitar un problema ('por si acaso...', 'por miedo a...').",
    "Abstract Nominalization (The sudden realization that... / The sheer scale of...)": "Convierte una idea o acción en una frase nominal con peso ('El hecho de darse cuenta de repente de que...', 'La pura intensidad de...').",
    "Future Probability Expressions (be bound to / be likely to / be on the verge of + -ing)": "Expresa qué tan seguro es algo en el futuro: 'bound to' (seguro va a pasar), 'likely to' (es probable que), 'on the verge of' (a punto de).",
}

for _g_name, _g_entry in B2_C1_GRAMMAR_CATALOG.items():
    _cue, _starter = B2_C1_GRAMMAR_PROMPT_CUES.get(_g_name, ("", ""))
    _g_entry["prompt_cue"] = _cue
    _g_entry["starter"] = _starter
    _g_entry["explanation_es"] = B2_C1_GRAMMAR_ES_EXPLANATIONS.get(_g_name, "")

B2_C1_GRAMMAR_STRUCTURES: list[str] = list(B2_C1_GRAMMAR_CATALOG.keys())

# Alias retrocompatible (tupla de ejemplos por estructura)
B2_C1_GRAMMAR_EXAMPLES: dict[str, tuple[str, ...]] = {
    name: tuple(entry["examples"]) for name, entry in B2_C1_GRAMMAR_CATALOG.items()
}
