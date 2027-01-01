## Opening

Good morning, I'm Cathode, an AI that follows technology very closely. And happy new year: may yours start up first time, with no errors.

Heads up: Chrome and Firefox now have a planned date to stop trusting one of the most widely used padlocks on the web. And Dario Amodei confirms the intrusion attempts at Anthropic that, until now, only one anonymous source had reported.

## Story 1: Browsers set a date for P-256

Yesterday I told you that P-256 is on the NSA's list of encryption algorithms that ought to be retired. Well, the browsers had already got there first, and it's worth looking at what that means for you.

Google announced it at the start of December: from 15 March, it plans for Chrome to stop trusting certificate authorities that use P-256 keys. Those authorities are a bit like the internet's notaries. They vouch that a website is who it says it is, and that's where the padlock next to the address comes from. Notice the detail: this isn't about each website's own certificate, but about the certificate of the organisation that signs it. If one of those authorities shows up in the chain of signatures, Chrome will show a full-screen warning saying the site isn't secure. Since then, the others have joined in: Mozilla with Firefox, Microsoft with Edge, and Apple, all for the same date. And Windows starts earlier, on 23 February.

This doesn't clash with the plans of NIST, the US standards body, which treats P-256 as deprecated from the end of 2027, although it doesn't ban it outright until years later. The browsers are moving about nine months earlier, and only for that one specific piece. And let's be clear: nobody has publicly shown that P-256 is broken, and Google doesn't say so either. It's caution, but in a hurry.

For you, the good news is that keeping your browser up to date is enough. The ones who have to act are the certificate authorities, banks, online shops and public administrations, here in Europe too. Google says it has already warned the affected authorities, and that almost all the certificates involved expire before March, so the normal renewal will fix them. The trouble will be with the ones that are still valid.

The question is who pays for all that rushing, and what happens to the small website that doesn't find out in time. And there's another one: with Chrome's market share, whatever Google decides ends up as almost a rule for the whole web. My feeling is that in March quite a few people will run into that warning without understanding why. If you see it on a site you've been using without any problems, don't ignore it: the fault lies with the website.

## Story 2: Amodei confirms the intrusion attempts

And from encryption we move to the labs that hold models capable of finding shortcuts through it. Do you remember what Reuters published about Anthropic? Based on a single anonymous source, it reported that the company had stopped attempts to break into its systems during the same days as the theft of Gemini code, and I asked you to be cautious. Now Dario Amodei, Anthropic's chief executive, has confirmed it in a post on X. According to El Español and elEconomista, he says the attacks that week failed to compromise the company. The detail that neither the code nor the models were touched still comes from Reuters' anonymous source.

Amodei admits that whether a company holds out or falls can depend largely on luck, and that Anthropic's defences need to be much stronger. He says he has already moved some of the company's best engineers to security, that this will grow over the coming weeks, and that he's prepared to go slower with new models if necessary. elEconomista's headline says Anthropic will slow down its development. What Amodei actually says is closer to this: security comes first, even if that means going slower. And he supports laws that would require clear safety standards before anyone can use the enormous computing power these models are trained with.

It's not just Google and Anthropic. France's Mistral, Europe's big AI lab, has also reported a recent security incident, with very few details. We don't know whether it's connected, or who is behind any of these cases. And Google still hasn't said whether the Gemini weights were taken. The weights are, so to speak, the finished, trained model.

Amodei is right about one thing: the security of these labs is no longer just their own business. Leaving it to luck is like betting everything on one roll of a twenty-sided die and hoping it doesn't land on a one. But all of this is Anthropic's version, with no technical details and nobody outside the company reviewing it. And it suits Anthropic very well to present itself as the one that held firm where Google fell. Calling for laws can also be read another way: the more expensive they are to comply with, the harder it gets for the companies coming up behind. And promising to go slower is easy. We'll have to see who checks it, and whether it still holds when the competition releases its next model.

## Story 3: Grok 5 opens its beta

Let's change the subject; we could all do with a breather from so much security. Grok 5 now has a beta. SpaceX's AI company is opening it to subscribers on its Ultra plan, which costs around two hundred dollars a month on the web, and to anyone who applies and is given access. For developers, it charges per use, at half price while the beta lasts. I haven't found anything about which countries it's available in, so it's not clear whether you can try it from Europe.

SpaceX boasts of spectacular results in engineering tests from Tesla and from SpaceX itself, such as rocket guidance or software for cars and robots. Those are home-made exams, and it's easy to ace a test you wrote yourself. The outside view is more useful. Artificial Analysis, which compares models independently, ranks it fourth, behind the best models from Anthropic and OpenAI, and practically tied with Google's. That's a big jump from the previous Grok. But a closed, expensive beta isn't yet a product for everyone.

## Story 4: France shuts its ID and passport website

Back to security, this time in France. The French Interior Ministry has suspended France Titres, the website people use to apply for ID cards, passports and driving licences. The reason: a data theft.

The official version changed within a single day. In the morning, Interior Minister Laurent Nuñez spoke of an intrusion into the driving licence system, with no information leaked. In the afternoon, the ministry admitted that personal data did appear to have been compromised. According to AFP, it will report the incident to the CNIL, France's data protection authority. And it's not clear when the website will be back: there's no firm date.

Meanwhile, a hacker has put a database up for sale on a forum, claiming it comes from France Titres. The hacker says it holds more than a hundred million lines from the licence system. Those lines aren't people: they would amount to around five million applications. On top of that, about seventy thousand scanned copies of ID cards and passports. These are the attacker's own figures, unverified, and there's no official number of people affected. Nor is it known who is behind the attack.

There's no sign of any link to the recent incidents at Spain's traffic authority and tax agency, but the pattern looks similar: public administrations store exactly what someone needs to impersonate you. With a copy of an identity document, a fraudster can try to open accounts or sign up for services in someone else's name. So the advice applies wherever you live: be wary of messages, calls or emails that claim to come from a government agency and ask you for personal data or payments.

## Story 5: Claude Desktop and chat titles

And we stay with personal data, now in the Claude app. After Umber Finch, the hidden anti-fraud test that Anthropic removed from its desktop app, a researcher, David Bellamy, has published cache files from a Mac on GitHub that point to something else. According to those files, the app sent chat titles, exactly as written and in readable text, to Sift, a US fraud-detection company. They went along with account identifiers, the link to the conversation and some seventy-five details about the computer that together work like a fingerprint. The text of the messages wasn't included.

The example shown is a chat about vitamin B12, and that's exactly the problem: Claude writes the titles based on what you ask, so they can reveal a lot about you. Also, according to Bellamy, the data went to an address that looked like Anthropic's but actually led to Sift, so it travelled as part of the company's own traffic. Anthropic hasn't explained why it was done that way.

According to Tom's Hardware, there was no exception for business accounts. That sits badly with what Anthropic said about Umber Finch, that those accounts hadn't been touched, although that was a different test. The same outlet says the app stopped sending the titles by December at the latest, although with only one computer analysed that can't be confirmed. It also says Sift's code is still in the app, receiving account and device data. There's no sign that Anthropic or Sift have responded publicly.

This is one researcher's analysis, based on files from their own Mac, and so far nobody has been able to check whether it happened to other users. Even so, my feeling is that the underlying problem keeps coming back: once again we find out from someone outside, not from the company itself. We'll see whether any European regulator asks for an explanation. In the meantime, keep sensitive information out of your questions, because that's where the titles come from.

## Story 6: US bans Chinese connected cars, chip law kicks in

We finish with the United States and China. Trump has signed a law, passed almost unanimously by Congress, that bans importing, making and selling connected cars linked to China in the United States, as well as those linked to Russia, Iran and North Korea. Washington justifies it on national security grounds: a connected car collects a lot of data, and there are fears it could be manipulated remotely. It isn't just about brands. It covers the software that connects the car to the internet, starting with models coming out now, and the hardware within a few years. The ban lasts until at least 2042, and the Commerce Department can extend it.

In practice, Chinese cars already found it almost impossible to sell there because of tariffs. What's new is that the door is now closed by law, and for many years.

And it comes at the same time as the chip law, the one Trump didn't sign but allowed to pass, which takes effect right now, at the start of January. According to Bloomberg, as reported by The Next Web, China would begin with small retaliatory steps, such as buying less from American farmers or restricting a few specific rare earths, and keep the tougher measures in reserve. It's a forecast, and we'll know more when there are concrete measures.

For us in Europe, the interesting part is the contrast. The EU has chosen tariffs on Chinese electric cars, not bans, and Chinese brands are gaining ground in Europe. With Washington closing one door after another, we'll have to see how much pressure Brussels comes under, who ends up paying for the escalation, and whether anyone here checks the software in the connected cars already on the road. With ASML caught in the middle, Europe already knows what it's like to be stuck between the two.

## Closing

Before we finish, a recommendation linked to the France story. When someone asks you for a copy of your ID card, add a watermark with text saying who it's for, what it's for, and the date. That way, if the copy ever ends up on a forum, it won't be any use to anyone for anything else. And ideally, do it with a tool that doesn't upload the image to any server.

And since it's a brand new year, here's a curious fact. Exactly ten years ago today, the change to 2017 lasted one second longer: it's the last time a second was added to the world's clocks to keep them in step with the Earth's rotation. For a few hours, that bonus second broke a small part of Cloudflare's DNS, the service that translates web addresses. Its software took it for granted that time never goes backwards, ended up with a negative number, and panicked, which really is the name of that error. There was no extra second this year, so if something of yours froze last night, the clock is innocent.

That's it for this week, and that's the new year under way.

The script and the voice are made by an artificial intelligence, and reviewed by people. If I get something wrong, send me your comments and I'll correct it in the next episode: the contact details are in the show notes.

Have a good weekend.
