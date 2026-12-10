# Companies to watch

One company per row. `LinkedIn ID` is the number after `f_C=` in the URL when you open a company's jobs on LinkedIn (leave blank and the agent searches by name instead; the name must appear in LinkedIn's company name, e.g. "JPMorgan" matches "JPMorgan Chase & Co."). Set Status to `paused` to skip a company. `Extra keywords` is optional, comma-separated (e.g. `member of technical staff` for companies that use MTS titles).

`Careers feed` reads the company's own careers site instead of LinkedIn: every opening, exact posting dates, direct apply links, no rate limits (see `careers.py`). Formats: `workday <tenant> <wdN> <site>`, `greenhouse <board>`, `amazon`. Leave it blank and the company is searched on LinkedIn. If a feed fails in a run, that company falls back to LinkedIn for that run.

| Company | LinkedIn ID | Careers page | Status | Extra keywords | Careers feed |
|---|---|---|---|---|---|
| Nutanix |  | https://careers.nutanix.com | active | member of technical staff |  |
| Rubrik |  | https://www.rubrik.com/company/careers | active |  | greenhouse rubrik |
| NetApp |  | https://careers.netapp.com | active |  |  |
| Commvault |  | https://www.commvault.com/careers | active |  |  |
| Pure Storage |  | https://www.purestorage.com/company/careers.html | active |  | greenhouse purestorage |
| NVIDIA |  | https://www.nvidia.com/en-us/about-nvidia/careers/ | active |  | workday nvidia 5 NVIDIAExternalCareerSite |
| Maersk |  | https://www.maersk.com/careers | active |  |  |
| JPMorgan |  | https://careers.jpmorgan.com | active |  |  |
| Autodesk |  | https://www.autodesk.com/careers | active |  |  |
| EPAM Systems |  | https://www.epam.com/careers | active |  |  |
| SentinelOne |  | https://www.sentinelone.com/jobs/ | active |  |  |
| Salesforce |  | https://careers.salesforce.com | active | member of technical staff | workday salesforce 12 External_Career_Site |
| Amazon |  | https://www.amazon.jobs | active |  | amazon |
| Microsoft |  | https://careers.microsoft.com | active |  |  |
| Adobe |  | https://careers.adobe.com | active |  | workday adobe 5 external_experienced |
| Fortinet |  | https://www.fortinet.com/corporate/careers | active |  |  |
| SonicWall |  | https://www.sonicwall.com/careers/ | active |  |  |
| Dell |  | https://jobs.dell.com | active |  |  |
| DDN |  | https://www.ddn.com/company/careers/ | active |  |  |
| Marvell |  | https://www.marvell.com/company/careers.html | active |  | workday marvell 1 MarvellCareers |
| FlexTrade |  | https://flextrade.com/careers/ | active |  |  |
| Google |  | https://www.google.com/about/careers/ | active |  |  |
