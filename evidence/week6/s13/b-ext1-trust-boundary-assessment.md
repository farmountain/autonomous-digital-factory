# B-EXT-1 Trust Boundary Assessment — Machine B side (DRAFT v1)

2026-11-14. READ-ONLY assessment. No cloud, no terraform plan/apply, no spend,
no config change.

Acceptance criterion under test: **event if Machine A is fully compromised, an
attacker still cannot (a) modify Machine B's verifier, (b) read B's private
keys, (c) forge B's verification results, or (d) delete B's already-verified
evidence.**

Scope of this DRAFT: Machine B's administrative custody, listening/exposure
surface, tailnet control-plane custody, and KMS/verifier custody design. It is
the offline/read-only layer of the B-EXT-1 Trust Boundary Assessment. Cloud
semantics (KMS behaviour, WORM deletion-resistance, BytePlus Witness) are
design-level only and are NOT validated (B-EXT-1 not provisioned).

---

## 1. Administrative control on Machine B (VALIDATED)

Local accounts (Win32_UserAccount, LocalAccount=True):
  Administrator       Disabled=True  SID ...-500   (built-in, DISABLED)
  CodexSandboxOffline Disabled=False SID ...-1004
  CodexSandboxOnline  Disabled=False SID ...-1005
  DefaultAccount      Disabled=True  SID ...-503
  Guest               Disabled=True  SID ...-501
  user                Disabled=False SID ...-1001  (<- this Hermes execution identity)
  WDAGUtilityAccount  Disabled=True  SID ...-504

Administrators group members (net localgroup administrators): Administrator, user.
  => `user` (the identity Hermes runs as) is a member of Administrators.
whoami returned laptop-mcd24d6f\user; `net session` was refused (Access denied)
  => current PowerShell is running NON-elevated despite the admin group.
UAC: EnableLUA=0x1 (UAC on), FilterAdministratorToken=0x1 (built-in admin is
  filtered/approved). GOOD default.

Remote-control services on B (Get-Service):
  TermService (RDP)     Stopped / Manual
  WinRM                 Stopped / Manual
  RemoteRegistry        Disabled
  ssh-agent             Disabled / Stopped
  SNMPTrap              Stopped / Manual
  RpcSs / RpcEptMapper  Running (normal Windows RPC infrastructure)

Windows Defender: AMService/RealTime/Antivirus/Antispyware all True (VALIDATED).

BitLocker: NOT VERIFIED. `manage-bde -status C:` and Get-BitLockerVolume both
returned "access denied" (non-elevated). Encryption status on B is UNKNOWN from
this session — recorded as NOT VERIFIED, not a fact.

## 2. Machine B listening / exposure surface (VALIDATED — full TCP+UDP)

Tailnet-facing (bound to Tailscale IP 100.89.10.58):
  UDP 137,138 (NetBIOS name/datagram, process 4=System)
  UDP 1900 (SSDP via 100.89.10.58), 53831 (pid 9984, among the 1900-family)
  => NO TCP 445 (SMB), NO 22 (SSH), NO 3389 (RDP), NO 5985 (WinRM) bound to the
  tailnet address. NetBIOS 137/138 present but SMB-over-NetBIOS needs TCP 139
  which is NOT bound on the tailnet IP.

LAN-facing (bound to Wi-Fi 192.168.18.5 / vEthernet 172.24.176.1):
  TCP 139 (SMB/NetBIOS) on 192.168.18.5 (process System)
  UDP 137,138,1900,2177 (NetBIOS, SSDP, WSD) on both LAN-facing interfaces
  No TCP 445, no 22/3389/5985 on the LAN either.

Other relevant:
  UDP 500 / 4500 (process 22808) -> IKE/IPsec NAT-T — consistent with a VPN
    client on B (see shared-egress note below).
  UDP 41641 (Tailscale WireGuard), 3702/49974 (WSD/UPnP), 5353 (mDNS), 5355
    (LLMNR), 5050 (pid 4960), 5355.
  Loopback only: adb (5037, pid 18476), bun dev server (9222, pid 13112),
    37777 (pid 33848 = bun), 42050.

Process note: pid 33848 = bun, pid 18476 = adb. Dev tooling bound to loopback
only; not exposed on tailnet/LAN.

## 3. Tailnet control-plane custody (VALIDATED from this node's tailscale status)

Tailnet: farmountain@gmail.com (stable TkEgHheq2d11CNTRL), MagicDNS
tail2298bc.ts.net. Peers visible from B:
  100.79.203.47 win-6ms6hqp94mv (Machine A)   windows
  100.74.111.7  laptop-mcd24d6f-1 (B Linux/WSL)
  100.89.10.58  laptop-mcd24d6f (B Windows)
  100.107.57.84 muse
  100.87.215.82 grokbot-user-154873042 (offline)

ALL peers are under the SAME tailnet and the SAME user identity
(farmountain@gmail.com, UserID 5218274568675950). Node capabilities include
is-owner and is-admin (from the earlier full dump). => There is ONE tailnet
admin controlling BOTH A and B today. Tailnet ACL/grants policy artefact:
NOT VERIFIED (control-plane admin-side read not performed).

## 4. Verifier / private-key / evidence custody

DESIGN (B-EXT-1 not deployed): asymmetric sign/verify keys K1..K4 are BytePlus
KMS asymmetric keys held in the CLOUD, NOT on B's disk. B's verifier invokes
KMS sign/verify over short-lived granted access rather than holding repeated
private keys. => a compromised A cannot exfiltrate K4's private half from B's
disk, because the private half is not there (design strength).

NOT YET REAL:
- B's verifier program (independent reconstruction + sign/verify) is design-only
  (no running verifier on B).
- B-EXT-1 evidence store + WORM deletion-resistance: NOT deployed.
- BytePlus Witness independent recording: NOT deployed / UNVALIDATED.
- Tailnet admin separation (A vs B): NOT separate today (single owner).
- NetBIOS 137/138 reachable on B's tailnet IP and LLMNR/mDNS broadcasters are
  present — worth an explicit ACL/hardening note before B hosts the verifier.

## 5. Assessment vs AC

(a) modify B's verifier:       NOT ESTABLISHED. No running verifier exists; the
                                custody of the future verifier is design-only.
                                Control-plane admin for both nodes is the same
                                owner, so "B has an administrator A cannot
                                control" is NOT currently true as a tailnet
                                separation (it may be acceptable that the SAME
                                human owns both, but that is NOT independent
                                custody — needs an explicit policy).
(b) read B's private keys:     BLOCKED BY DESIGN (partial). If KMS holds the
                                private halves, they are not on B's disk; B's
                                disk custody of any local material is NOT yet
                                audited. BitLocker at-rest encryption on B is
                                NOT VERIFIED.
(c) forge B's results:          N/A offline. B's verifier signing is not
                                deployed; design says KMS-backed sign/verify +
                                external Witness independent record.
(d) delete B's verified evidence: NOT VALIDATED. Depends on WORM
                                object-lock / retention + audit export — a
                                BytePlus cloud semantic not yet provisioned.

Direct exposure finding: A cannot reach B over the tailnet via SSH/RDP/WinRM/SMB
TCP (no such TCP listener on 100.89.10.58). This is a POSITIVE for the AC's
lateral-movement vector, though NetBIOS 137/138 and LLMNR/mDNS are present.

## 6. Verdict

  Trust Boundary admin/custody independence (A vs B):   NOT ESTABLISHED
  B remote-control services (RDP/WinRM/RemoteRegistry/ssh): minimal & stopped  (POSITIVE)
  B tailnet-facing surface:                             narrow (no SSH/RDP/SMB TCP)  (POSITIVE)
  Independent tailnet admin separation A-vs-B:          NOT TRUE today (single owner)
  B private-key exceptionality via KMS:                 design strength, UNVALIDATED
  Deletion-resistance of verified evidence (WORM):      NOT VALIDATED (not deployed)
  BitLocker at rest on B:                               NOT VERIFIED (needs elevation)

Overall: B-EXT-1 Trust Boundary = NOT ESTABLISHED (as expected; not deployed).
Network-independent verifier custody is a DESIGN goal, not yet a fact.

## 7. Open / follow-up (offline, before any provisioning GO)

- BitLocker status on B (re-run elevated) — at-rest confidentiality of B's
  future verifier config/keys.
- Tailnet ACL/grants policy artefact + decision on single-owner admin
  separation (independent B custody) or an explicit audited policy that the
  same human owning both is accepted.
- Value-free inventory/ACL of any local verifier/credential material before B
  hosts the verifier.
- NetBIOS 137/138, LLMNR, mDNS hardening before B runs the verifier.
- These are recorded as follow-ups; none create cloud state or cost.

## Notes
- Captures were made READ-ONLY; the .ps1 sweeps were written under /mnt/d and
  removed; no B config changed; no cloud/terraform/plan/spend.
- wmic is not present on this Windows build; account/group queries used CIM
  + net, which is the correct API.
