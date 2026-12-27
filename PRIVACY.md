# EVE Quartermaster & EQMBot Privacy Policy

Effective and last updated December 26, 2026.

## Optional EQM Commander reporting

**Hauling.** The optional Hauling mode adds system names, travel event times, log line numbers and manual marks to the local combat JSON. EQM stores these details and calculated trip statistics privately for the linked pilot only if you confirm a hauling import or enable **Include hauling** for a saved history pairing. The choice persists for the lifetime of a remembered link. Trips can be saved without damage. Disconnecting ends future uploads. To remove saved trips from EQM, delete the associated recording in My Journey. The local file remains separate.

Commander saves optional display names and pronunciations with the original pilot names in `pilot-names.json` on your PC. These settings stay local. Clear both fields and save to remove an alias.

Commander is a separate Windows beta. It saves selected pilot recordings and settings in local files. You can delete these files on your PC. If you explicitly pair the recorder, the hosted service checks the game log listener against your linked pilot and keeps a temporary session tied to your account and character. The service receives cumulative damage, hit counts, largest hits, other combat line counts and the damage span. No target names, raw log rows, file paths or audio are sent. The private My Journey view displays the latest totals.

Single-use codes expire after five minutes by default. A live upload session lasts up to six hours. A final upload ends the session and leaves the last totals available for 15 minutes. Never share a pairing code or upload credential.

**Remember this PC.** You can extend code validity to 15 or 60 minutes. Separately, you can enable reconnection for one pilot for 1, 7 or 30 days. The default is one recording. Windows protects a separate reconnect credential under your user profile. EQM keeps its digest, account and pilot references, authorization version, expiry and history preference in Redis. The app uses this credential when you start another recording with Reconnect selected. The link can end early if the server cache is cleared. **Forget on PC** removes the local copy. **Disconnect and clear** in My Journey revokes the server link and removes live totals. Issuing a replacement code has the same effect on the previous link.

**Saved combat history.** Importing a recording or enabling history for a new pairing stores the linked character, recording times, damage timestamps, line numbers, amounts, directions, available system names, other-line counts and any labels you add. The history is private to your account and persists after disconnect. You can delete a recording in My Journey. Reports match against your existing Journey ship and system samples when viewed. Deleting Journey data removes that context but leaves separately saved recordings and their supplied system names intact.

## Operator and scope

This policy covers the EVE Quartermaster (EQM) service at https://eqm.easyduneadmin.app and its EQMBot Discord integration, operated by **n00bgames on Discord**. Contact **n00bgames** on Discord for privacy questions, data requests, deletion requests, security concerns or abuse reports. Provide enough information to identify your account, but never send passwords, bot tokens, API keys or EVE refresh tokens.

EQM is independently hosted software. Other installations have their own operators; contact that installation's operator about its records and practices. This service is independent of Discord and CCP Games.

## Information the service processes

- **EQM accounts:** account identifiers, email address, display name, account roles, authentication/security records and preferences. Password-based accounts store a password hash, not a recoverable password.
- **Authorized EVE information:** character, corporation and alliance identifiers and data enabled through EVE SSO or entered manually. Depending on enabled features and authorization, this can include skills, queues, PI colonies, assets, wallet records, industry, structures, orders, contacts, calendar records and in-game location history. Features have their own permissions, consent requirements and collection controls. Public EVE/killboard information may be retained independently of a private account connection.
- **Records you submit:** surveys, plans, reports, event details, messages, uploads and other records you intentionally enter or publish through enabled EQM features.
- **Discord interactions:** Discord user, server, role, channel, application and interaction IDs; the command and supplied options; and a short-lived interaction token needed to deliver the requested response. Pasted scans and target/pilot names are part of the submitted command. EQMBot does not read arbitrary Discord conversations, message history or your Discord password. It receives commands sent to the application and checks current member roles and channel identity through Discord.
- **Account pairing and administration:** a link between your Discord identity and EQM account, selected scopes, encrypted paired credentials, one-time pairing-code hashes, server command policies and configured public watches.
- **Operational information:** request times, network/IP information, request paths, response status, job status, security/audit events and delivery diagnostics may appear in hosting or service logs.

## Purposes and permissions

Information is used to authenticate users, provide requested EQM tools and Discord commands, enforce permissions and quotas, deliver explicitly configured notifications/watches, maintain reliability and investigate abuse or security problems. EQMBot does not sell Discord API data, provide it to advertisers or data brokers, or use submitted Discord command content to train AI models. Its commands do not use an external conversational AI service.

The Discord integration uses scoped EQM API credentials. A shared public-tools key cannot read private character datasets. Personal PI, skill and survey commands require a verified link to your own EQM account and the selected scopes. Character datasets additionally require current ownership, appropriate ESI consent and collection enabled. Discord role/channel permission cannot override these checks. Other EQM features retain their normal owner, staff, corporate or sharing rules; using the bot does not broaden them.

## Disclosure and external services

- **Discord** receives command requests, replies, attachments and configured watch messages through its platform. Personal PI/skill/survey replies are ephemeral; public-data replies default to ephemeral and require explicit user and server permission to be shared. Ephemeral means restricted Discord visibility, not end-to-end encryption or deletion from Discord's systems.
- **CCP/EVE ESI, zKillboard and the configured community PI source** may receive the public query identifiers or names necessary for the selected operation. For example, public identity/Local Scan resolution sends pilot names or IDs to EVE services. The community PI import does not receive your private surveys or colony data. Private EVE tokens are not sent to Discord or the public community source.
- **Hosting and explicitly configured delivery providers** process information needed to run this installation or deliver enabled notifications. Authorized operators may access records for support, administration and security. Staff access within EQM follows its feature permissions.
- **Recipients of information you share** can retain copies. Discord server members can see permitted public replies/watch messages; anyone with access to an explicitly published EQM report can see its published contents. Unlinking cannot retract copies already delivered or downloaded.
- Information may also be disclosed when reasonably necessary to comply with applicable law or protect the service and its users.

Provider processing is governed by the providers' own policies, including [Discord's Privacy Policy](https://discord.com/privacy) and [CCP's Privacy Policy](https://www.ccpgames.com/privacy-policy). Hosting and provider processing may take place in different countries.

## Storage and retention

Bot/application credentials and active pairing credentials are encrypted in the server database. Generic integration keys are authenticated using stored hashes; EQMBot also stores an encrypted copy of credentials it needs to use. One-time pairing codes expire after ten minutes. Standard pairing/public bot keys expire after ninety days unless revoked earlier; expiry is an access limit, not a promise that every metadata record is deleted then.

During normal operation, EQMBot command jobs expire after six minutes. Encrypted command inputs and interaction tokens are cleared when a job completes, errors or expires. Job metadata is normally removed after one day. Expired pairing-code records are normally cleaned up one day after expiry. Watch delivery records are normally removed after ninety days. Cleanup requires the application to be running, so outages can delay it.

Account links and their encrypted paired credentials remain until replaced, unlinked or removed. Server policies, watch targets/baselines, account records, API-key metadata, audit records and other EQM datasets are retained while needed for their functions or until removed through the applicable controls or an operator-reviewed request. There is no blanket automatic deletion deadline for all EQM data. Public-source history may remain even after a private connection is removed. Hosting logs and historical backups follow separate operational retention and may outlast live records; removal from historical backups is not immediate. Restores must respect recorded deletion requests.

## Your controls and requests

Use **Profile → EQMBot account connection → Unlink Discord account** to remove your link and revoke its paired key. Use **Profile → Integration API keys** to revoke other keys. Revocation stops future authorized use; it does not erase every audit record or delivered response. Existing EQM privacy controls let you change supported consent, collection, sharing and history preferences. You can revoke EVE authorization through EVE's account controls. Server administrators can remove the bot or ask the operator to disable server policies and watches.

Contact **n00bgames on Discord** to request access, correction or deletion of account/bot information, or to report privacy/security concerns. We may need to verify control of the affected account. Requests are reviewed without unnecessary delay, subject to applicable rights and necessary security/legal retention. Do not post sensitive data or credentials in a public issue or server channel.

## Browser storage and security

EQM uses browser storage/cookies as required for sign-in, remembered sessions and preferences. These policy pages contain no advertising, analytics scripts or external tracking resources. We use scoped permissions, credential hashing/encryption and access checks, but no system can guarantee absolute security. Report suspected unauthorized access promptly to **n00bgames**.

## Eligibility and changes

The service is not directed at children below Discord's minimum age or the applicable legal minimum. Meet the eligibility rules of Discord, EVE Online and your jurisdiction. Policy changes will be published here with a revised date. Material changes to collection or disclosure should be communicated before they take effect where required.

[Terms of Service](/terms-of-service.html) · [Return to EQM](/)
