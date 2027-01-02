<picture>
  <source media="(min-width: 641px) and (prefers-color-scheme: dark)" srcset="https://npuforge.org/readme/top/os-whoisonline-dark.svg">
  <source media="(min-width: 641px) and (prefers-color-scheme: light)" srcset="https://npuforge.org/readme/top/os-whoisonline-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://npuforge.org/readme/top/os-whoisonline-narrow-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://npuforge.org/readme/top/os-whoisonline-narrow-light.svg">
  <img src="https://npuforge.org/readme/top/os-whoisonline-light.svg" alt="os-whoisonline - Everyone connected, in one table. os-xgs-npu turns two, December 2024 to December 2026. Thank you to everyone who tested, reported and contributed. Happy New Year 2027." width="100%">
</picture>

<p align="center">⚠️ <a href="https://npuforge.org/before-you-install/"><b>Before you install</b></a>: no warranty &middot; official source and licence</p>

<p align="center">
  <a href="https://github.com/AbdelmonemAwad/os-whoisonline/releases/latest"><img alt="the newest release" src="https://img.shields.io/github/v/release/AbdelmonemAwad/os-whoisonline?sort=semver&amp;style=flat-square&amp;label=release&amp;color=8250df"></a>
  <a href="https://github.com/AbdelmonemAwad/os-whoisonline/actions/workflows/checks.yml"><img alt="checks on main" src="https://img.shields.io/github/actions/workflow/status/AbdelmonemAwad/os-whoisonline/checks.yml?branch=main&amp;style=flat-square&amp;label=checks"></a>
  <a href="https://www.bestpractices.dev/projects/17976"><img alt="OpenSSF Best Practices" src="https://www.bestpractices.dev/projects/17976/badge"></a>
  <a href="LICENSE"><img alt="licence: BSD-2-Clause" src="https://img.shields.io/badge/licence-BSD--2--Clause-blue.svg?style=flat-square"></a>
  <a href="#what-is-tested"><img alt="OPNsense 26.7" src="https://img.shields.io/badge/OPNsense-26.7-d94f00.svg?style=flat-square"></a>
  <a href="https://github.com/AbdelmonemAwad/opnsense-arabic"><img alt="the page in English and in Arabic" src="https://img.shields.io/badge/GUI-English%20%C2%B7%20Arabic-2da44e.svg?style=flat-square"></a>
  <a href="https://github.com/AbdelmonemAwad/os-xgs-npu"><img alt="part of os-xgs-npu" src="https://img.shields.io/badge/part%20of-os--xgs--npu-9a6700.svg?style=flat-square"></a>
</p>

# Who Is Online for OPNsense

One table of everyone connected: captive portal, OpenVPN, IPsec and WireGuard sessions side by side.

**How to use its page**, tab by tab, with pictures and what each value means:
[the user guide](https://npuforge.org/docs/manual/who-is-online/), and
[the same in Arabic](https://npuforge.org/ar/manual/who-is-online/).

> **1.0.5, the newest release (2026-12-28),** says why a disconnect could not be done. The first part,
> released in 1.0.0 (2026-12-02): the four services read into one table, each service only for a user
> who may open its own page, and a Disconnect for a portal login and an OpenVPN client. It ran on the second XGS 3300 and the XGS 136,
> both OPNsense 26.7.9_1, on 2026-11-22 and again on 2026-11-29 and 2026-11-30: what ran, and what did
> not, is under [What is tested](#what-is-tested).
>
> The releases since change its [self-check](#self-check): **1.0.1 (2026-12-20)** fails a part when
> OPNsense writes every block rule of one direction commented out, and carries the stricter origin
> lines in every source file; **1.0.2 (2026-12-21)** looks again, every 5 seconds for a minute at the
> most, for configd or cron not running before it warns; **1.0.3 (2026-12-22)** sees cron stopped while
> jobs it had started still run; **1.0.4 (2026-12-26)** switches nothing off where OPNsense's backend is
> away ([the releases' notes](https://github.com/AbdelmonemAwad/os-whoisonline/releases)).

<p align="center"><b>Contents:</b> <a href="#what-it-does">What it does</a> &middot; <a href="#what-it-does-not-do">What it does not do</a> &middot; <a href="#limits">Limits</a> &middot; <a href="#not-yet-and-why">Not yet, and why</a> &middot; <a href="#what-is-tested">What is tested</a> &middot; <a href="#installation">Installation</a> &middot; <a href="#updates">Updates</a> &middot; <a href="#where-it-fits">Where it fits</a> &middot; <a href="#licence">Licence</a></p>

## What it does

**Reporting: Who Is Online** (XGS: Who Is Online, order 64, when os-xgs-npu is installed), one page:

- **the sources** - each service as its own page reads it, through the same configd action, so a session
  here is the one that page shows, read a moment apart:

  | service | the action | what is a row |
  |---|---|---|
  | Captive Portal | `captiveportal status`, then `captiveportal list_clients` | a session of a zone that is on - its allowed addresses and MAC addresses too, which the portal keeps as sessions of their own, an allowed subnet as written; with the portal's service stopped, the sessions whose address the zone's pf table still holds (`pfctl -T show`), as those still pass |
  | OpenVPN | `openvpn connections client,server` | a client of one of this firewall's server instances |
  | IPsec | `ipsec list status` | an IKE session that is established: a road warrior's users a row each, where VPN: IPsec: Status Overview has one row for their connection |
  | WireGuard | `wireguard show` | a peer whose last handshake is at most 300 s old, OPNsense's own rule for "online" on VPN: WireGuard: Status |

- **the columns** - the service; what the session runs through (the zone, the instance or the connection,
  by the name OPNsense's configuration gives it); the user - the portal's login, OpenVPN's user name or
  else the certificate's common name, IPsec's EAP or XAuth identity or else the remote identity,
  WireGuard's peer by the name its instance gives its key; the address - the portal client's, OpenVPN's
  and IPsec's virtual address where one was given, else the address it connects from, WireGuard's
  endpoint; since when; the traffic in and out; and a link to the service's own page, filtered to the
  session where that page reads a search from its address (OpenVPN, IPsec). The traffic in and out and the
  link start hidden, in the grid's column chooser; the page's notes are in its full help switch, and a
  line under an empty grid says why nobody is listed, but not while a service cannot be read;
- **the traffic** - each service's own count, as its page shows it: the portal's is the client's IP
  traffic, with what the coprocessor carried where os-xgs-npu's portal overlay runs; OpenVPN's is its
  encrypted link; IPsec's the session's security associations; WireGuard's the peer's transfer. In is what
  came from the user or peer, Out what went to it;
- **the cards** - one for each service: how many are connected through it, or that it is not running (no
  zone on, its service stopped with nobody let in still passing, no instance, strongSwan not running), or
  that it could not be read, with the first line of what it said - and the other three read all the same.
  The captive portal stopped while clients it let in still pass is amber, with their count: Services'
  stop ends the portal's web servers and its background process, not its rules and tables, so they go on
  passing with no timeout and no accounting, and nobody new can log in. A reading the page could not get
  at all - an HTTP error, a session expired - makes the four cards say so;
- **who sees what** - the page has a privilege of its own, *Reporting: Who Is Online*. configd reads every
  service as root, so each service's sessions go only to a user who may open that service's own page,
  by OPNsense's own `ACL::isPageAccessible()`: Services: Captive Portal, Status: OpenVPN, Status: IPsec,
  VPN: WireGuard: Status. Of a service the user may not open, the card says so and nothing else - not
  its state, not its count;
- **Disconnect** - on a captive portal login and an OpenVPN client, by the service's own action. Only for
  a user who may call that service's own disconnect, only for a session the service lists at that
  moment, asked first; configd takes it from the web GUI and the administrators only, as it takes
  OPNsense's own IPsec disconnect. IPsec has none here: its own disconnect ends a whole connection,
  every road warrior on it; WireGuard has no disconnect at all. Where the portal or OpenVPN gives no
  answer that can be read, the page says that the session could not be disconnected and why, as that
  service's card does: that none came in time, or the first line of what came instead of one;
- **Disconnect, the portal** - its `captiveportal disconnect` with the reason its Sessions page gives. Not
  on a zone's allowed address or MAC address: that is the zone's setting, whose session the portal makes
  once, as its background process starts, so one disconnected would stay out - a printer, a server - until
  the portal starts again. It is changed in Services: Captive Portal: Administration. A stopped portal's
  login can be disconnected too; nobody can log in again until the portal starts, and the dialog says so;
- **Disconnect, OpenVPN** - its `openvpn kill`, for one client and never more. OpenVPN 2.7's kill takes a
  real address only as `udp:<IPv4>:<port>` or `tcp:<IPv4>:<port>`, and reads anything else as a
  certificate's common name, ending every client of the instance that has it; the real address its
  status lists carries the socket's protocol (`udp4:`, `tcp4-server:`, `udp6:`). So the client is ended
  by its real address in the form the kill takes, by the protocol it is listed with. Where that finds
  nothing - an IPv6 client, or an IPv4 one of an instance that listens for both families, which OpenVPN
  keeps as an IPv6 address - it is ended by its common name, in quotes so that a name with a space is
  that name, and only when no other client the instance lists has that name. Otherwise it is not
  disconnected, and the page says why: the clients of a certificate several share can be ended only
  together, on VPN: OpenVPN: Connection Status. A name with a colon, or longer than the 127 bytes the kill
  keeps, is not sent either. Where nothing was ended and the instance still lists the client, the page
  says it could not be disconnected;
- **Disconnect, on XGS** - the portal's own disconnect takes the session's address out of the zone's pf
  table and kills its states at once, and one it roamed to at its background process's next round,
  which comes every 5 s; a connection the coprocessor forwards outlives its pf state until os-xgs-npu
  takes the session's connections out of hardware, at its next pass, every 2 s. So where os-xgs-npu is
  installed, the session's connections are dropped on the coprocessor first where XGS: Settings has "Cut
  in hardware" on - its `hwdrop`, as os-blocklists and os-quota use it, 5 s at most - then the portal
  disconnects the session, and once the zone's table holds none of its addresses (waited for a second at
  a time, 15 s at most) every connection of those addresses is handed back to the host, dropped or still
  forwarded, where pf turns it away as a new connection. The hand-back asks no setting, as os-xgs-npu's
  does not. With "Cut in hardware" off nothing is dropped first: the session's connections in hardware
  end at os-xgs-npu's own next pass once the portal has let the session go, or at the hand-back,
  whichever comes first. On the second XGS 3300 it was os-xgs-npu's pass, before the portal's answer, and
  the hand-back then found nothing left to hand back (the figures are under Limits). An address still in the table after the wait, or one pf could not be
  asked about, is not handed back; the page says how many, and the system log names them. A drop still
  running at its deadline is waited for, 10 s at most, before the hand-back.
  OpenVPN's clients are not put in hardware - by os-xgs-npu's source a tunnel's interface is no way out
  the coprocessor can send by, which is not measured yet - so its kill is all there is;
- **when it reads** - when the page opens, at its Refresh (the grid's own too) and after a Disconnect,
  once for the cards and the grid together. configd keeps that reading 5 s: the grid's search, sort and
  paging, each a request of its own, use it, and one later than that reads the services again. A filter
  by service is in the grid's header. The In and Out headers say, on hover, what each service counts.

Nothing is kept: no history of who was where - the services keep their own logs - no state, no settings.
A Disconnect writes one line to the system log.

## What it does not do

- **It keeps no history.** Who is connected now, read live.
- **It changes nothing but a session it is told to disconnect**, through the service's own action. It
  writes nothing to `config.xml`.
- **It reads no other VPN.** Tailscale, ZeroTier and NetBird, where their plugins are installed, are not
  among the sources.
- **It disconnects no IPsec session and no WireGuard peer**, for the reasons above.

## Limits

- **A WireGuard peer that has gone stays a row for up to five minutes**: WireGuard says only when a peer's
  last handshake was, and OPNsense's rule calls it online for 300 s after. WireGuard keeps no start time;
  the column shows the last handshake instead.
- **A stopped portal: who is still let through.** `list_clients` goes on listing the sessions after the
  portal's service is stopped (the first lab), and the stop leaves the zones' rules and pf tables as they
  were: this page shows the sessions whose address the zone's table still holds, under the amber card, as
  they still pass. With none, or the sessions not to be read, the card says "not running". A zone that is
  off has no portal rules at all - its interfaces' own rules decide - so its old sessions are no rows.
- **OpenVPN: the clients of this firewall's server instances.** An instance of this firewall's own
  connecting out to a server is no row, and neither is a peer-to-peer instance, which OPNsense's script
  lists among the clients: they are this firewall's own tunnels, on its OpenVPN page. A client instance
  whose socket does not answer, which OPNsense's script lists among the servers, is told apart by
  `config.xml`.
- **OpenVPN: one certificate for several clients.** Where an instance lets clients share a certificate
  (duplicate-cn) and OpenVPN can find a client only by its common name - an IPv6 one, or any of an
  instance listening for both families - the plugin does not disconnect it: OpenVPN's kill would end every
  client of that name. VPN: OpenVPN: Connection Status ends them all together. A client OpenVPN finds by
  its real address - an IPv4 one of an instance listening on IPv4 - is ended alone. OpenVPN 2.7.9 on
  OPNsense 26.7.9_1 lists a UDP IPv4 client's real address as `udp4:<IPv4>:<port>`, measured on both
  appliances on 2026-11-22, and such a client was ended alone, by its real address. The TCP and IPv6
  forms are from OpenVPN's source, not measured.
- **IPsec: established sessions.** An IKE session still connecting, or one being replaced in a rekey, is
  no row.
- **The counts are the services'.** The portal's were whole with os-xgs-npu's overlay on OPNsense 26.7.9_1
  on the second XGS 3300, and IPsec's on it and on the XGS 136 with tunnel flows on (the first lab, below).
  This page's rows gave each service's own figures on the appliances: the portal's, IPsec's, OpenVPN's
  and WireGuard's (below).
- **Disconnect in hardware is measured on the second XGS 3300 and the XGS 136**, with an IPv4 portal
  session of a client that also has IPv6 addresses. On the XGS 3300 the last frame through the coprocessor
  came 0.23 to 0.27 s after configd took the action with "Cut in hardware" on, and 0.66 to 1.13 s after with
  it off; the action's answer came 2.4 to 4.5 s after, the hand-back's wait included. On the XGS 136, with it
  on, the last data came 0.22 s after and the answer 1.4 s after.
- **A connection from an address the session roamed to can go on for a few seconds** (XGS 136): the download
  of an IPv6 one stopped 0.2 s after the action, came back half a second later, and was over with the action's
  answer, 2.4 s after. The portal lets such an address go at its own next round, every 5 s, and until then pf
  still passes what the coprocessor no longer holds.

## Not yet, and why

- **an IPv6 address a portal session roams to, in hardware, then Disconnect, on the XGS 3300** - it ran on
  the XGS 136 only ([What is tested](#what-is-tested)).
- **a plain OPNsense** - the lab's OPNsense virtual machine could not be started for these runs.
- **OpenVPN's TCP and IPv6 clients** - only a UDP IPv4 client was tried.
- **other VPNs** - later, where their plugins are installed.

## What is tested

On 2026-11-20, from the first part's branch ([#1](https://github.com/AbdelmonemAwad/os-whoisonline/pull/1),
which became 1.0.0), away from an appliance, and again on 2026-11-30 at its last code change - the
checks, run under Python 3.14, PHP 8.5 and node 24 (pyflakes under Python 3.11); main's checks of
2026-12-22 gave the same counts, but for the strings (below):

- **the collector** - `tools/test-sessions.py`, 71 checks on what OPNsense 26.7.9's four actions answer,
  recorded in their shapes in `tools/fixtures/` (every address a documentation one, every key made up): a
  row for each session with its user, address, start and traffic, an allowed subnet as written, none for a
  zone that is off, a client instance, an IKE session still connecting or a peer silent for more than
  300 s; `[]` and `{}` taken as answers, not failures; the portal not running without a zone on, before
  anything of it is asked; its service stopped, the sessions its zone's table still holds rows under the
  stopped state, none with an empty table, all where pf cannot be asked, and the table read with pfctl;
  OpenVPN with no instance or no server, a client instance's failing socket told apart by `config.xml`;
  IPsec's "ipsec not active", WireGuard with no instance; os-xgs-npu told by its `hwdrop.py`; an answer
  that is no answer that service's error with its first line, and the other services read all the same; a
  source that raises, an action that hangs, no configctl; one JSON object printed and exit 0 whatever
  happens, and nothing written;
- **the disconnect** - `tools/test-disconnect.py`, 93 checks with stand-ins for configctl, pfctl,
  os-xgs-npu's hwdrop and OpenVPN 2.7.9's management kill - its command-line parser, its split of the
  victim at its colons, the address matched with its protocol and family, every client of a common name:
  the portal's own disconnect with its page's reason, none for a zone's allowed address or MAC address;
  with os-xgs-npu the session's connections dropped first, with every address it has, and every connection
  of them handed back once the zone's table holds none of them, with "Cut in hardware" off too - a roaming
  address waited for, one still there after the wait or one pfctl did not answer for not handed back and
  named; nothing done in hardware without os-xgs-npu, without hwdrop.py, with one that does not load, or
  for OpenVPN; hwdrop raising, slow, stuck in its driver or waiting for the flow table's lock never holding
  the disconnect past its deadline, a step left at its deadline waited for before the hand-back, and none
  beside one still running; a session gone, in another zone, gone in between, a portal that does not
  answer - what was dropped handed back at once; what came in place of a service's answer, or that none
  came in time, passed on; an OpenVPN client ended by its real address as 2.7 takes it, by protocol, and by
  its common name only where that finds nothing and no other client has the name - quoted, a name with a
  space that name - never a name OpenVPN would read as another, `gone` only where the instance no longer
  lists the client; anything that is not a session the service lists refused before anything is asked; no
  signal handler and no timer;
- **the page's API** - `tools/test-mvc.php`, 65 checks with stand-ins of OPNsense's MVC, its four services'
  models and its ACL's own `urlMatch()`, with the services' own privileges as their ACL files have them at
  26.7.9: the services read afresh only where the page asks, the ACL asked a service at a time; every
  session and the four cards for a user who may open every page, each named as its service's own page
  names it; for a user who may open some, only theirs and of the others a card that says so and nothing
  else, and no other service's model read; Disconnect only on the portal's logins and OpenVPN's clients,
  and only for a user who may call that service's own disconnect; the stopped portal's state; the filter
  by service; each field checked for its form, a subnet among them; an answer that cannot be read said on
  the cards; a model that cannot be read leaving its sessions named by their keys; Disconnect only by
  POST, only for a session in its service's form, OpenVPN's how and why passed on in their form, what a
  service that gave no answer said, and that the self-check has it switched off;
- **the page's script** - `tools/test-page.js`, 82 checks under node with a stand-in jQuery: the cards
  before a reading, from the grid's own answer in each state, the stopped portal amber, and after an HTTP
  error; the lines about os-xgs-npu and about a user who may see no service; the filter in the grid's
  request, the services read afresh on the first request, at Refresh - the grid's own too - and after a
  Disconnect, not on a search, sort or page; the In and Out headers' help; every value written as text,
  markup in one shown and never run; Disconnect offered only where the API allows it, asked first - a
  stopped portal's login told it cannot log in again - sent as the session's own, a spinner beside Refresh
  while it runs, said when it fails, with what the service answered, when OpenVPN finds the client only by
  a name others share or cannot take, when it ended more than one, when the zone still lets some of its
  addresses through, and when the self-check has it switched off, which a line above the sessions says too;
- **the installation** - `tools/test-install.py`, 32 checks in a temporary root: every file laid down with
  its mode and taken away by the removal and by the package's, the menu at XGS 64 or under Reporting,
  nothing copied with a syntax error, nothing run and no state made, the compiled page thrown away and no
  other page's, configd's Disconnect for the web GUI and the administrators only, its reading kept 5 s,
  nothing done by the package's removal in an upgrade;
- **how a release is laid down** (2026-12-27) - `tools/test-copy-files.py`, 41 checks: each file whole, by a
  rename, and none of them where the disk has no room for all; the release keys it holds and no other; and what
  the package's removal takes of a release installed over it;
- **the self-update** - `tools/test-self-update.py`, 67 checks, as os-blocklists has it, and a repository
  with no release said as none, not as a failure - only where GitHub's page of the latest release leads to
  the list of releases itself; a redirect to a release's page, one with no Location or to anywhere else, a
  200 and no answer at all leave the 404 said as before;
- **the self-check** - `tools/test-selfcheck.py`, 24 checks: the disconnect's part passing on the answers of
  OPNsense 26.7's actions, and failing where one is not read as the table reads it or an action is gone, of a
  service this firewall uses alone; no answer, and nothing switched, where configd or the action's program
  gave none; no disconnect while the part is off; and `tools/test-selfcheck-core.py`, 262 checks of the
  self-check's common part, written here by os-xgs-npu's self-check kit;
- **the strings** - `tools/check-strings.py`: each of the 72 strings the GUI shows is in `source.json`;
  all 72 have their Arabic in opnsense-arabic;
- **the rest** - every installed file removed by the uninstaller (`tools/check-uninstall.sh`), `php -l`,
  `py_compile` and pyflakes, `sh -n`, `node --check`, XML and JSON, nothing private, no Arabic in the
  code, the copyright line, and the page kit (kit).

On the appliances, before this code: the first lab ran a prototype of the collector on the second XGS 3300
and the XGS 136 (OPNsense 26.7.9_1, 2026-11-18). Each of the actions answered in 0.09 to 0.15 s. With
os-xgs-npu's portal clients in hardware and its overlay on, on the XGS 3300, the portal's count of a
client that moved 13.2 GiB in 30 s grew by 14,592,689,377 bytes - the payload with its IP and TCP headers -
within a minute of the end. 500,000,000 bytes through an IPsec tunnel grew its counters by 502,318,018
bytes on the XGS 3300, the tunnel's flow in hardware there, and by 502,245,972 on the XGS 136, and the sum
of `ipsec list status` was the tunnel's own on both. That lab also found the two portal behaviours this
page answers above: `list_clients` failing while no zone has run since the update, and listing the
sessions after the service is stopped.

**On the appliances, this plugin, 2026-11-22**, installed from a `git archive` of the branch with
`install/install.sh`, on OPNsense 26.7.9_1 with a build of os-xgs-npu from before its 0.2.0-alpha.1.3:

- **the second XGS 3300** (01:15-01:36 UTC): the installation in 1.7 s, XGS: Who Is Online at order 64,
  16 of 16 files the tree's, `config.xml` unchanged, and `configctl -f whoisonline list` in 0.45 s; the
  four cards as found (the portal "No zone is on.", OpenVPN and WireGuard "No instance runs.", IPsec one
  row); a portal zone on F1, the row's In the portal's own count, read together, with 6000 datagrams of a
  30 s stream all received; the portal stopped, the client still passing, the card amber with its count of
  1, and its login disconnected, the last frame 0.249 s after configd's line; Disconnect with "Cut in
  hardware" on, 4 connections dropped on the coprocessor, the last frame 0.246 s after configd's line, the
  answer at 4.446 s, and nothing after it; with it off, the last frame at 1.128 s and the answer at
  4.451 s; an allowed address, an allowed /28 and an allowed MAC address each a row with no Disconnect,
  and the action refusing them; the lab IPsec tunnel's row within the service's two readings, and the card
  "strongSwan is not running." with strongSwan stopped; who sees what, by privilege, with users in memory;
  an OpenVPN server instance's client, its real address `udp4:<IPv4>:<port>`, ended by the plugin by that
  address, the server listing 0 clients a second after; a WireGuard peer, a row named by the peer, with no
  Disconnect; 10 requests of the page read the services 4 times; configd's Disconnect refused to a user
  outside its groups; three installations over each other; the system log the only place of its lines;
  and the removal, nothing left;
- **the XGS 136** (later that day, over its F1 port): the installation in 1.65 s and `list` in 0.41 s, with
  os-xgs-npu found; the lab IPsec tunnel's row equal to `ipsec list status`, and a second IPsec connection
  from a lab machine with certificates, its user the certificate's name, its row gone once its peer
  stopped; an OpenVPN client, a row with the server's figures, ended by its real address; the 136's own
  OpenVPN client instance no row, and its process stopped for a read: the read took 10.47 s and the other
  services were read all the same; a WireGuard peer, a row with `wireguard show`'s figures, still there at
  a handshake 282 s old and gone at the next read, about 312 s; three installations over each other; and
  the removal, nothing left and no `config.xml` saved by any step.

**Again, 2026-11-29 and 2026-11-30**, with os-xgs-npu 0.2.0-alpha.1.3 released, the plugin as
it was then, first without the self-update's answer with no release and then with it (below), the same way:

- **the second XGS 3300** (2026-11-29, 10:11-10:26 and 14:53-15:09 UTC): the installation in 1.7 s, `list`
  in 0.45-0.47 s; the cards as found; the portal zone's 30 s stream, 5957 of 5999 datagrams received in
  the first run and 5998 of 5998 in the second; the stopped portal's login disconnected, the last frame
  0.227 s and 0.242 s after configd's line; Disconnect with "Cut in hardware" on, 6 and 2 connections
  dropped on the coprocessor, the last frame at 0.268 s and 0.247 s, the answer at 2.444 s and 4.428 s;
  with it off, the last frame at 0.701 s and 0.660 s, the answer at 3.416 s and 3.412 s, and nothing to
  hand back; the allowed rows; the lab IPsec tunnel's row, read only; and the removal, nothing left;
- **the XGS 136** (2026-11-29 10:11-10:16 UTC, and 2026-11-30 00:17-00:22 UTC): the installation in
  1.65-1.67 s, `list` in 0.40-0.42 s, the four cards and the page's API view (4 cards, 1 row); the lab
  IPsec tunnel's row, in three rounds each run, within the service's readings before and after it, the
  tunnel not restarted; and the removal in 1.21 s, nothing left;
- **with that answer**, on the second XGS 3300 (2026-11-30, 02:23-02:33 UTC): installed in 1.74 s,
  `list` in 0.45-0.46 s; `self-update.py check` with no release published answered "no release is
  published yet" (status `none`), exit 0, in 1.89 s; the portal zone again, the row's In and Out between
  two of the portal's own readings, at once and a minute on, 6000 of 6000 datagrams received, and the
  stopped portal's login disconnected, the last frame 0.238 s after configd's line;
- **with that answer, on the XGS 136** (2026-11-30, 14:34-14:38 UTC): the earlier lab install taken
  away by its own `uninstall.sh` in 1.21 s, exit 0, nothing left and `config.xml` unchanged; then the
  branch piped to the appliance with `git archive`, its 26 files equal to the archive's, and installed in
  1.63 s, 16 of 16 files the tree's, XGS: Who Is Online at order 64, `config.xml` unchanged; `list` in
  0.39-0.41 s, with os-xgs-npu found; the portal "No zone is on.", OpenVPN and WireGuard "No instance
  runs.", IPsec running with its one connection and no row, as the service had no tunnel up at that time;
  the page's API view with its 4 cards in 0.46 s; `self-update.py check` with no release published
  answered "no release is published yet" (status `none`), exit 0, three times out of three, in 5.98 s,
  0.19 s and 0.19 s.

That answer then took its present form: no release only where GitHub's page of the latest release leads to
the list of releases itself (the self-update's checks, above). Read against GitHub on 2026-11-30, that page
of this repository, which had no release then, gave no release, as on the appliances.

The self-check, before each release, as its notes say: on OPNsense 26.7.10 on both appliances on
2026-12-02, it passed at boot (1.0.0); on the XGS 136 and the second XGS 3300 on 2026-12-06, 7/7 before
and after the install (1.0.1); on the second XGS 3300 on 2026-12-21, 7/7 before and after, and with
configd stopped for 10 seconds os-pimd's self-check with the same file waited 12 seconds and passed 7/7
(1.0.2); on the second XGS 3300 on 2026-12-22, 7/7 before and after the install, and with cron stopped
while three of its jobs' children ran it said cron is not running after 61 seconds of looking again,
and counted 7/7 with cron started again (1.0.3).

**A Disconnect that cannot be done**, on the second XGS 3300 with OPNsense 26.7.11 on 2026-12-28, pressed on
the page's own row of a portal session made for it, 1.0.4 first and then this code. With each of the three,
1.0.4 said only "It could not be disconnected."; this code adds why:

- the portal's program away: "Captive Portal: Its answer could not be read. Execute error";
- the program there and giving no answer: "Captive Portal: It did not answer in time.", after 30 seconds;
- the portal's list away while the row still stands on the page: as the first.

With the program back, the same button ended the session with both: the row went, and the system log had its
line.

**A portal session on the XGS 136**, 2026-12-30, 22:53-22:55 UTC, OPNsense 26.7.11 with os-xgs-npu as it stood
that night, 1.0.5 of this plugin: a zone on the LAN bridge for the test, one client let in, a download of
200 Mbit/s in hardware from the XGS 3300, and Disconnect in its eighth second as the page sends it:

- **the row** - one session, the client's three addresses (IPv4, IPv6 and link-local) in the zone's table, read
  in 0.6 to 0.9 s;
- **by IPv4** - one connection dropped in hardware, the last data 0.22 s after the command, the answer 1.4 s after;
- **by the IPv6 address the session had roamed to** - one connection dropped in hardware and one handed back, the
  last data 2.36 s after the command and the answer 2.37 s after, with half a second without data before it came
  back ([Limits](#limits));
- **after each** - no row left in the flow table with the answer, none six seconds later, and no state in pf; its
  line in the system log.

Not tested: a plain OPNsense; an IPv6 address a portal session roams to on the XGS 3300;
OpenVPN's TCP and IPv6 clients; the self-update's present form answering that no release is published, on
an appliance; and an update from the page's Update button. In its present form the self-update took 1.0.2 on the second XGS 3300 on 2026-12-21, run by the runner of XGS: Updates'
*Plugins* tab, `plugins.py update os-whoisonline`, called from a shell - one of the seven plugins updated
there that evening ([os-xgs-npu#1409](https://github.com/AbdelmonemAwad/os-xgs-npu/issues/1409)).

## Installation

It is not in the OPNsense plugin repository, so there is no `pkg install os-whoisonline`. Its releases,
each with its package, are under
[Releases](https://github.com/AbdelmonemAwad/os-whoisonline/releases).

**From a checkout** of this repository, on the firewall, as root:

```sh
sh install/install.sh
```

It checks the PHP with `php -l` and the Python with `py_compile` before anything is copied, copies `src/`
onto `/usr/local`, puts the page in the menu (`place-menu.sh`: XGS with os-xgs-npu, Reporting without),
and tells configd. Nothing is run until the page is opened. Safe to run again: where the
disk has no room for the new files, the ones before stay as they were. No package is needed beside
it: Python and PHP are OPNsense's own.

`sh install/uninstall.sh` removes its files, its menu entry, its self-check's record and the page as PHP
compiled it. It has no settings, so nothing of it stays behind but what any OPNsense plugin leaves in
`config.xml`: its privilege, *Reporting: Who Is Online*, in the users and groups it was given to, which
names a page that is gone and is harmless. System: Access: Users and Groups take it off.

**From a package**, attached to each release: `tools/make-package.sh` builds it on a firewall, and
`release.yml` in a FreeBSD virtual machine for each release, as os-blocklists does.

## Updates

As os-blocklists: taken by hand, to this repository's **releases** - from **XGS: Updates**, its *Plugins*
tab, where an os-xgs-npu that lists this plugin is installed (0.2.0-alpha.2 or later), or by running
`/usr/local/opnsense/scripts/whoisonline/self-update.py` (`check` to ask). A release is installed only as
signed with the project's release key (`release.json` and its Ed25519 signature, the public key in
`release-keys/`), only forward, by the `install/install.sh` it carries. No cron entry runs it. Where no
release is published, a check says "no release is published yet" (status `none`), not a failure.

## Where it fits

It is one part of the [os-xgs-npu](https://github.com/AbdelmonemAwad/os-xgs-npu) project, which puts OPNsense on Sophos XGS hardware, and works the way its other plugins do: changes by pull request, a release installed from **XGS: Updates**, its Arabic in [opnsense-arabic](https://github.com/AbdelmonemAwad/opnsense-arabic)'s catalogue. It installs the same on a plain OPNsense, where a Disconnect is the service's own action alone and the page says so.

<!-- selfcheck: begin - written by os-xgs-npu's tools/selfcheck/generate.py from selfcheck.json -->

## Self-check

At boot, after every update of OPNsense and after every install or update of the plugin, Who Is Online looks at
what it relies on in OPNsense as it is on this firewall now: the files, classes, methods, configd actions and
templates its `contract.json` names, and what its own checks read (`configctl whoisonline selfcheck` runs it by
hand). Where something of a part no longer holds, that part alone is switched off - the rest of the plugin
and the traffic go on - and OPNsense's status, the bell in its header, names it, where it is in use, until a
later check passes again: within the hour, at the next boot or after the next update. Each part in use that is
switched off is an error line in the system log under `whoisonline`, which os-xgs-npu's problem reporter sends,
keeps or leaves as its owner chose.

| Part | Switched off | What it looks at |
|---|---|---|
| Disconnect | A disconnect asked from the page is refused, with why, and the page says so above the sessions. The table of who is online is still read and shown. | Where a zone of the captive portal is on, or this firewall has an OpenVPN server: that service's answers read as the table reads them - the session a row names is the one a disconnect ends - and the configd actions its sessions are listed and ended by. |

Also looked at, each a warning in the system log that switches nothing off: IPsec's and WireGuard's answers,
which have no disconnect, read as the table reads them (`others-read`), and what else the page uses of OPNsense's.

What cannot be looked at for a while - a library of PHP's or Python's left out in the middle of an
update, the firewall short of memory or room - is no failure: every part stays as it is, on or off,
a line in the system log says so, and the next hour looks again. What still fails after three hours of that,
with the library still left out, has failed.

The self-checks of all the plugins installed look one after another, so that they do not load the firewall
together; one that has waited half an hour for its turn looks all the same. The record of the
last one is `/var/db/os-whoisonline/selfcheck.json`. It cannot see what no file and no command shows - how OPNsense
behaves with real traffic - which os-xgs-npu's behaviour tests look at on a lab appliance before a release
reaches anyone.

<!-- selfcheck: end -->

## Licence

BSD 2-Clause - see [LICENSE](LICENSE).
