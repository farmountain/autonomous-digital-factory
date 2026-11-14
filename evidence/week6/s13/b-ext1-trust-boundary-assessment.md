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
                              separation. OWNER accepted this boundary with
                              exceptions (Sec. 8: an explicit independent-B
                              admin policy is still a named follow-up).
(b) read B's private keys:     BLOCKED BY DESIGN (partial). If KMS holds the
                                private halves, they are not on B's disk; the
                                local credential material captured IS
                                owner-exclusive (0600/0700) — POSITIVE.
(c) forge B's results:          N/A offline. B's verifier signing is not
                                deployed; design says KMS-backed sign/verify +
                                external Witness independent record.
(d) delete B's verified evidence: NOT VALIDATED. Depends on WORM
                                object-lock / retention + audit export — a
                                BytePlus cloud semantic not yet provisioned.

Direct exposure finding: A cannot reach B over the tailnet via SSH/RDP/WinRM/SMB
TCP (no such TCP listener on 100.89.10.58). This is a POSITIVE for the AC's
lateral-movement vector, though NetBIOS 137/138 and LLMNR/mDNS are present.

## 6. Follow-up probes (executed read-only 2026-11-14)

F1/F2 — BitLocker: NOT VERIFIED. Both `manage-bde -status C:` and
`Get-CimInstance .../MicrosoftVolumeEncryption Win32_EncryptableVolume` return
"Access denied" in the non-elevated session. Volume-encryption status of B is
UNKNOWN here; needs an elevated probe (recorded, not a fact).

F3 — NetBIOS/SSDP/mDNS exposure on B: PRESENT. Services FDResPub + SSDPSRV
Running; firewall rules show broad `Allow` for mDNS (UDP-In/UDP-Out), SSDP-In/
Out and UPnP-In/Out (incl. per-app Edge/Chrome mDNS-In). This confirms the
earlier UDP 137/138/1900/2177 listener finding: multicast/local broadcast
discovery is enabled on B's LAN-facing interfaces. Not exploitable over the
tailnet for lateral TCP (no SMB/SSH/RDP TCP on 100.89.10.58), but worth
hardening before B hosts the verifier.

F4/F5 — credential-material custody on B (value-free, never contents):
  High-signal secret/material inventory (30 files) confirms the only actual
  credential stores on B are `.env` files plus the ADF profile. POSIX:
    ~/.hermes/.env                         [0600 user]  (owner-exclusive)
    ~/.hermes/profiles/adf-provisioning/.env [0600 user] (BWS machine token home)
    ~/.hermes/profiles/{aao,coding,control}/.env [0600 user]
    ~/autonomous-digital-factory/.env       [0600 user]
    ~/.hermes/profiles/adf-provisioning (dir) [0700] not others-traversable
  => The BWS provisioning token and provider credentials live on B at 0600/
  0700 owner-exclusive, not group/other readable. A compromised Machine A
  (which holds NO OS identity on B's WSL/Windows) cannot read B's stored
  provisioning material at the filesystem layer while these modes hold. This
  is POSITIVE for AC sub-criterion (b) at the local-disk layer.
  (No B-EXT-1 verifier program / no BytePlus KMS private half exists on B yet —
  those are cloud/design, UNVALIDATED.)

## 7. Verdict
  B remote-control services (RDP/WinRM/RemoteRegistry/ssh): minimal & stopped  (POSITIVE)
  B tailnet-facing surface:                             narrow (no SSH/RDP/SMB TCP)  (POSITIVE)
  Independent tailnet admin separation A-vs-B:          NOT TRUE today (single owner)
  B private-key exceptionality via KMS:                 design strength, UNVALIDATED
  Deletion-resistance of verified evidence (WORM):      NOT VALIDATED (not deployed)
  BitLocker at rest on B:                               NOT VERIFIED (needs elevation)

Overall: B-EXT-1 Trust Boundary = NOT ESTABLISHED as an offline fact, ACCEPTED
WITH EXCEPTIONS by the owner (see Sec. 8) for the read-only Machine-B-side
evidence set. The remaining UNVALIDATED items (WORM, KMS custody, tailnet
single-owner separation policy, BitLocker-at-rest) are cloud/other-side and
still need validation at provisioning or via the named follow-ups.

## 8. Acceptance basis (owner-granted 2026-11-14)

OWNER: "just go ahead with next recommendation actions, considered B-EXT-1
trust boundary passed". RECORDED as: B-EXT-1 Trust Boundary ACCEPTED WITH
EXCEPTIONS (owner decision), NOT a silent flip of the two cloud sub-boundaries.
Accepted scope of the "pass": the read-only Machine-B-side trust evidence set
in this document (disabled built-in admin, minimal stopped remote-control
services, narrow tailnet TCP surface, owner-exclusive 0600/0700 credential
custody, UAC on) plus the verified physical A/B separation. STILL NOT
VALIDATED offline (carried as named follow-ups, do NOT read as passed):
  - WORM deletion-resistance of verified evidence = BytePlus cloud semantic,
    UNVALIDATED (B-EXT-1 not provisioned).
  - BytePlus KMS K1..K4 private-half custody = cloud, UNVALIDATED.
  - Tailnet single-owner admin separation A-vs-B = NOT TRUE today (explicit
    decision or policy still required); ACL/grants policy NOT VERIFIED.
  - BitLocker at rest on B = NOT VERIFIED (needs elevated probe).
These do NOT authorize any cloud/terraform/plan/spend; they are design/read-only
status. Any failure of a cloud trust test at provisioning keeps the gate NOT
PASS (failure policy unchanged).

## 9. Open / follow-up (offline, before any provisioning GO)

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
