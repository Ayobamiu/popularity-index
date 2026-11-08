# W2 B4 — Written permission request drafts

**Status:** Drafts only. Do **not** send from this repo or any agent. The owner sends these.
**Decision:** [decisions/W2-platforms.md](../../decisions/W2-platforms.md) (owner approved B4).
**Research:** [research/v2/W2-platforms.md](../../research/v2/W2-platforms.md) option B4.

B4 platforms named in that research: **Dailymotion** (primary) and **Bilibili** (same written-approval ask; research notes lower chance of success, unverified).

---

## 1. Dailymotion

### Who to contact

| Channel | URL / address | Why |
|---|---|---|
| Help Center request form (preferred first step) | https://faq.dailymotion.com/hc/en-us/requests/new | Official support intake; form categories include **API support** and **Partnership Request** ([Help Center](https://faq.dailymotion.com/hc/en-us/requests/new)). |
| Terms of Use (cite in the letter) | https://legal.dailymotion.com/en/terms-of-use/ | §2.6: automated access needs prior written approval ([ToS](https://legal.dailymotion.com/en/terms-of-use/)). |
| Developer docs (cite what we would call) | https://developers.dailymotion.com/docs/browse-large-video-catalog | Public catalog browse / date filters; public metadata available without authentication ([docs](https://developers.dailymotion.com/docs/browse-large-video-catalog)). |
| Legal (US entity contact from ToS annex) | `legal@dailymotion.com` | Listed as contact for Dailymotion Inc. in the Terms Data Protection Annex ([ToS](https://legal.dailymotion.com/en/terms-of-use/)). Use if the Help Center ticket is not enough. |

Do **not** use `dpo@dailymotion.com` or `feedback@dailymotion.com` as the primary ask — those are DPO / processor-feedback contacts in the same annex, not partnership approval.

### What the index would collect, and how often

- **Signal:** for each tracked person and each UTC day, the **count of public videos** returned by Dailymotion’s public video search/catalog API for that person’s name in a `created_after` / `created_before` window for that day (same approach as the keyless probe in research/v2/W2-platforms.md; API result totals are capped, historically at 1,000 per query — [catalog docs](https://developers.dailymotion.com/docs/browse-large-video-catalog), research probe).
- **Fields kept:** aggregate **counts only** (person id, day, integer count). Optionally short-lived request metadata for debugging. **Not** kept: video files, thumbnails, comments, account credentials, or personal data of viewers/uploaders beyond what is needed to form the count.
- **How:** HTTPS GET to the official Data API (documented public catalog endpoints). No scraping of HTML pages; no login; polite rate limits and a descriptive User-Agent.
- **How often:** **once per day** as part of the automated daily index update (idempotent; re-runs for the same day do not change the committed count).
- **Purpose:** one platform plug-in in a transparent, non-commercial popularity ranking of people (research / public interest). Counts feed a rank-based score; raw view inflation on one platform has bounded effect.

### Ready-to-send request letter

Subject: Request for written approval — daily public video search counts for a research popularity index

Hello Dailymotion API / Partnerships team,

I maintain a small, open research project that ranks people by how much public attention they receive across platforms (a transparent “popularity index”). We already use keyless, terms-compliant sources such as Wikipedia pageviews. We would like to add Dailymotion as one more public-attention signal.

Your Terms of Use say that access by automated processes needs prior written approval (https://legal.dailymotion.com/en/terms-of-use/, section 2.6). I am writing to ask for that approval.

What we would do, if you approve in writing:

- Call your official public Data API once per day (documented catalog / search with date filters; see https://developers.dailymotion.com/docs/browse-large-video-catalog).
- For each person in our list, record only an integer: how many public videos match their name and were created on that UTC day.
- Store counts only. We will not download or redistribute video files, train AI models on your content, sell access, or place ads.
- Use a low request rate and a clear User-Agent that identifies the project and a contact email.

We will not start any automated access until we have your written approval. If you prefer a different endpoint, field set, rate limit, or attribution line, please say so and we will follow it.

Thank you for considering this.

[Owner name]  
[Owner email]  
[Project URL or short description]

### What reply counts as permission

**Counts as permission:** a written reply (Help Center ticket answer, email from a `@dailymotion.com` address, or signed letter) that **expressly approves** automated access to collect the daily public video **counts** described above (or a narrower variant they specify), for research / ranking use, with any rate or attribution conditions they set.

**Does not count:** silence; an auto-ack; a marketing reply; “please create a Studio app” without addressing automated-access approval; or approval only for managing the owner’s own uploaded videos.

Until that written yes is on file, **do not** ship a live Dailymotion fetch in the daily update.

---

## 2. Bilibili

### Who to contact

| Channel | URL / address | Why |
|---|---|---|
| Open Platform feedback email (preferred) | `openplatform-feedback@bilibili.com` | Official contact for Open Platform consultation / business cooperation on the Open Platform docs “contact” page ([open.bilibili.com/doc/4](https://open.bilibili.com/doc/4)). |
| Open Platform home | https://open.bilibili.com/ | Entry point for documented APIs and developer onboarding. |
| Developer service agreement | https://open.bilibili.com/agreement/developer-service | Open Platform rules; automated fetching of platform/data without written consent is restricted ([agreement](https://open.bilibili.com/agreement/developer-service)). |
| User agreement (crawler ban) | https://www.bilibili.com/blackboard/activity-OwgwaE23Cm.html | §5.6(3): no bots/spiders/crawlers to obtain platform services, content, or data without prior explicit written permission ([user agreement](https://www.bilibili.com/blackboard/activity-OwgwaE23Cm.html)). Research also cited https://bilibili.com/blackboard/era/mF8ZYQRgNDBGWD3j.html for the same ban ([research](../../research/v2/W2-platforms.md) [61]). |

### What the index would collect, and how often

- **Signal (requested):** for each tracked person and each UTC day, an integer **count of public videos** (or another official public-attention metric Bilibili designates) matching that person’s name for that day.
- **Fields kept:** aggregate **counts only** (person id, day, integer). **Not** kept: video files, danmaku, private user data, or content used to train models.
- **How:** only through a route Bilibili **documents and authorizes in writing**. Research found no lawful keyless API for arbitrary public video lookup; the documented Open Platform archive APIs are for authorized creators’ own works ([research](../../research/v2/W2-platforms.md) [62]). This letter asks them to name an approved method.
- **How often:** **once per day** for the automated index update, within any rate limits they set.
- **Purpose:** same non-commercial research ranking as above; China / young-audience coverage the other platforms miss.
- **Caveat (unverified):** research rates chance of approval lower than Dailymotion; treat a “no” or silence as decline and do not scrape.

### Ready-to-send request letter

Subject: 书面许可申请 / Request for written permission — daily public video counts for a research popularity index

您好，哔哩哔哩开放平台团队：

我在维护一个小型公开研究项目，用各平台上的公开关注度给“人物”做透明排名（popularity index）。我们已使用符合条款的无密钥数据源（例如维基百科浏览量）。希望在获得贵方书面许可后，将哔哩哔哩作为一个平台信号加入指数。

贵方用户协议写明：未经哔哩哔哩事先明确书面许可，不得以机器人、爬虫等自动方式获取平台服务、内容或数据（https://www.bilibili.com/blackboard/activity-OwgwaE23Cm.html）。开放平台开发者服务协议也对未经书面同意的自动化获取作出限制（https://open.bilibili.com/agreement/developer-service）。因此特致函申请书面许可。

若获批准，我们计划：

- 仅按贵方指定的官方接口或书面批准的方式，每天查询一次；
- 对名单中每个人，只保存一个整数：该 UTC 日与其姓名匹配的公开视频数量（或贵方指定的等价公开指标）；
- 不下载或再分发视频文件，不将内容用于训练 AI，不出售数据，不投放广告；
- 遵守贵方规定的频率、字段范围与署名要求。

在收到书面批准之前，我们不会对哔哩哔哩进行任何自动化访问。若贵方有指定联系人、申请表或仅面向机构的数据合作流程，请告知，我们按该流程办理。

谢谢审阅。

[Owner name]  
[Owner email]  
[Project URL or short description]

(English duplicate of the same ask may be pasted below the Chinese body if desired; the Open Platform contact page is Chinese-first.)

### What reply counts as permission

**Counts as permission:** a written reply from Bilibili (email from an official `@bilibili.com` address, Open Platform ticket, or signed letter) that **expressly grants** prior written permission for automated collection of the daily public **counts** (or a named official API/product and scope they define), including any rate, field, and attribution conditions.

**Does not count:** silence; a generic “register as a developer” pointer with no written grant for this use case; creator-only archive access for videos the project does not own; or third-party scrapers.

Until that written yes is on file, **do not** ship a live Bilibili fetch or scraper.

---

## Owner checklist (send only)

1. Fill `[Owner name]`, `[Owner email]`, and project URL in each letter.
2. Send Dailymotion via Help Center (**Partnership Request** or **API support**), keep the ticket id; escalate to `legal@dailymotion.com` only if needed.
3. Send Bilibili to `openplatform-feedback@bilibili.com`.
4. File the full reply text under `decisions/` or a permissions folder when it arrives (later task). Do not build live collectors before permission exists.
5. Agents must not contact these platforms.
