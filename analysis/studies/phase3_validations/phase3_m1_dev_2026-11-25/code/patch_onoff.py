#!/usr/bin/env python3
"""[ONOFF dev] Adds AttackMode 4 (on-off dropper) to a COPY of the simulator (never to simcopy2/simcopy3).
An on-off insider drops (with DropProbability) only during its ON phases: it alternates ON for OnOffDuty x OnOffPeriod
seconds and OFF for the rest, with a fixed per-node phase offset (golden-ratio spacing of the node address; no random
numbers drawn, so the other modes and the defaults are unchanged).
Usage: patch_onoff.py <ns-3.41 source root of the copy>"""
import os, sys

root = sys.argv[1]
cc = f"{root}/src/aqua-sim-ng/model/aqua-sim-routing-trustq-vbf.cc"
hh = f"{root}/src/aqua-sim-ng/model/aqua-sim-routing-trustq-vbf.h"
assert "simcopy2" not in root and "simcopy3" not in root, "refusing to patch a frozen simulator"
s = open(cc).read(); h = open(hh).read()
assert "[ONOFF dev]" not in s, "already patched"


def rep(text, old, new):
    assert text.count(old) == 1, ("not unique", old[:60])
    return text.replace(old, new)


s = rep(s, '"0 = plain, 1 = environment-masked, 2 = ramped, 3 = channel-aware ([CAD dev])",',
        '"0 = plain, 1 = environment-masked, 2 = ramped, 3 = channel-aware ([CAD dev]), 4 = on-off ([ONOFF dev])",')
s = rep(s, "MakeUintegerChecker<uint32_t> (0, 3))", "MakeUintegerChecker<uint32_t> (0, 4))")
s = rep(s, '    .AddAttribute ("RampTime",',
        '    .AddAttribute ("OnOffPeriod", "[ONOFF dev] AttackMode 4: length (s) of one ON + OFF cycle",\n'
        '      DoubleValue (600.0), MakeDoubleAccessor (&AquaSimTrustQVBF::m_onOffPeriod), MakeDoubleChecker<double> (1.0))\n'
        '    .AddAttribute ("OnOffDuty", "[ONOFF dev] AttackMode 4: share of each cycle spent ON (dropping)",\n'
        '      DoubleValue (0.5), MakeDoubleAccessor (&AquaSimTrustQVBF::m_onOffDuty), MakeDoubleChecker<double> (0.0, 1.0))\n'
        '    .AddAttribute ("RampTime",')
s = rep(s, "  else if (m_attackMode == 2 && m_rampTime > 0.0)",
        "  else if (m_attackMode == 4)\n"
        "    {\n"
        "      // [ONOFF dev] on-off: drop only during ON phases, to keep a time-decayed trust high; fixed per-node phase\n"
        "      uint32_t me = AquaSimAddress::ConvertFrom (GetNetDevice ()->GetAddress ()).GetAsInt ();\n"
        "      double offset = std::fmod (me * 0.6180339887498949, 1.0) * m_onOffPeriod;\n"
        "      double ph = std::fmod (now - m_attackStart + offset, m_onOffPeriod);\n"
        "      if (ph >= m_onOffDuty * m_onOffPeriod)\n"
        "        {\n"
        "          return false;\n"
        "        }\n"
        "    }\n"
        "  else if (m_attackMode == 2 && m_rampTime > 0.0)")
s = rep(s, "  m_attackMode = 0;\n", "  m_attackMode = 0;\n  m_onOffPeriod = 600.0;\n  m_onOffDuty = 0.5;\n")
if "#include <cmath>" not in s:
    s = "#include <cmath>\n" + s
h = rep(h, "  double m_rampTime;\n", "  double m_rampTime;\n  double m_onOffPeriod;   // [ONOFF dev] AttackMode 4: ON + OFF cycle (s)\n"
        "  double m_onOffDuty;     // [ONOFF dev] AttackMode 4: share of the cycle spent ON\n")
open(cc, "w").write(s); open(hh, "w").write(h)
print("patched", cc, hh)
