# Security

## Reporting a vulnerability

**Not in a public issue, please.** Report it privately through GitHub -
[**Report a vulnerability**](https://github.com/AbdelmonemAwad/os-whoisonline/security/advisories/new),
on the Security tab - where it stays between you and the project, and the fix can be prepared before anything is
public. Without a GitHub account, write to **security@npuforge.org**. Either way, include:

- what is affected - its page and what it configures;
- the appliance, the version you installed, and the OPNsense version;
- how to reproduce it, and what you saw.

This is one person's project, worked on in the evenings: expect an answer within days, not hours.
A fix is made in a pull request and the reporter credited in it, unless they ask not to be.

## What is supported

The newest version on `main`, and the newest release where there are releases. Fixes go there,
with no backports.

## Worth knowing before you report

- A session shown to a user who may not open its service's own page, a Disconnect that reaches a session the user may not disconnect or another than the one named, or a user name, an address or a key shown or logged where it should not be, is a problem - report it here.
- **Never send a configuration backup.** It holds keys and passwords.
