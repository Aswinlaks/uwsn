/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * Copyright (c) 2016 University of Connecticut
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License version 2 as
 * published by the Free Software Foundation;
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program; if not, write to the Free Software
 * Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  USA
 *
 * Author: Robert Martin <robert.martin@engr.uconn.edu>
 */

#include <string>
#include <vector>
#include <iomanip>   // [PHYOBS] logging only
#include <sstream>   // [PHYOBS] logging only

#include "ns3/nstime.h"
#include "ns3/simulator.h"
#include "ns3/log.h"
#include "ns3/double.h"
#include "ns3/uinteger.h"
#include "ns3/pointer.h"
#include "ns3/trace-source-accessor.h"

#include "aqua-sim-header.h"
#include "aqua-sim-header-mac.h"
#include "aqua-sim-energy-model.h"
#include "aqua-sim-phy-cmn.h"
#include "ns3/boolean.h"            // [PHYS dev]
#include "ns3/abort.h"              // [PHYS dev]
#include "ns3/node-list.h"          // [PHYS dev]
#include "ns3/mobility-model.h"     // [PHYS dev]
#include "ns3/tag.h"                // [PHYS dev]
#include "aqua-sim-net-device.h"   // [PHYS dev]
#include <cmath>                     // [PHYS dev]

//Aqua Sim Phy Cmn

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("AquaSimPhyCmn");
NS_OBJECT_ENSURE_REGISTERED(AquaSimPhyCmn);

namespace {
std::map<uint32_t, double> g_lastUndec;   // [CAD dev] node address -> latest arrival start of an UNDEC fate (no RNG used)
std::map<uint32_t, Ptr<Node> > g_addrNode;   // [PHYS dev] Aqua-Sim address -> node, built once on first use
// [PHYOBS] logging only (development copy, ca_comparison 2026-10-23): one line per arrival, written where its fate is
// decided. [PHYOBS] holds observer-visible fields only; [PHYEVAL] adds the MAC sender and packet uid for the evaluator.
void
PhyFateLog (uint32_t node, Time arrival, Time dur, bool ok, uint32_t tx, uint64_t uid)
{
  std::ostringstream a, b;
  a << std::setprecision (17) << "[PHYOBS] node=" << node << " t=" << arrival.GetSeconds ()
    << " dur=" << dur.GetSeconds () << " res=" << (ok ? "OK" : "UNDEC");
  b << std::setprecision (17) << "[PHYEVAL] node=" << node << " t=" << arrival.GetSeconds ()
    << " res=" << (ok ? "OK" : "UNDEC") << " tx=" << tx << " uid=" << uid;
  NS_LOG_UNCOND (a.str ());
  NS_LOG_UNCOND (b.str ());
  if (!ok)   // [CAD dev] remembered for the channel-aware attacker (read only when AttackMode = 3)
    {
      std::map<uint32_t, double>::iterator it = g_lastUndec.find (node);
      if (it == g_lastUndec.end () || it->second < arrival.GetSeconds ())
        {
          g_lastUndec[node] = arrival.GetSeconds ();
        }
    }
}
} // namespace

// [PHYS dev] marks an arrival that is detected but will fail to decode (carried with the packet to CollisionCheck)
class AquaSimPhysCrcTag : public Tag
{
public:
  static TypeId GetTypeId (void)
  {
    static TypeId tid = TypeId ("ns3::AquaSimPhysCrcTag").SetParent<Tag> ().SetGroupName ("AquaSimNG")
      .AddConstructor<AquaSimPhysCrcTag> ();
    return tid;
  }
  virtual TypeId GetInstanceTypeId (void) const { return GetTypeId (); }
  virtual uint32_t GetSerializedSize (void) const { return 0; }
  virtual void Serialize (TagBuffer) const {}
  virtual void Deserialize (TagBuffer) {}
  virtual void Print (std::ostream &os) const { os << "PhysCrc"; }
};
NS_OBJECT_ENSURE_REGISTERED (AquaSimPhysCrcTag);

double
AquaSimPhyCmn::LastUndecodableStart (uint32_t addr)   // [CAD dev]
{
  std::map<uint32_t, double>::const_iterator it = g_lastUndec.find (addr);
  return it == g_lastUndec.end () ? -1e300 : it->second;
}

AquaSimPhyCmn::AquaSimPhyCmn(void) :
    m_powerLevels(1, 0.660),	/*0.660 indicates 1.6 W drained power for transmission*/
    m_sinrChecker(NULL)
{
  NS_LOG_FUNCTION(this);

  m_updateEnergyTime = Simulator::Now().GetSeconds();
  m_preamble = 1.5;
  m_trigger = 0.45;
  //GetNetDevice()->SetTransmissionStatus(NIDLE);
  //SetPhyStatus(PHY_IDLE);
  //m_ant = NULL;
  m_channel.clear();
  //m_mac = NULL;

  m_ptLevel = 0;
  m_PoweredOn = true;

  m_RXThresh = 0;
  m_CSThresh = 0;
  m_CPThresh = 10;
  m_pT = 0.2818;
  m_EnergyTurnOn = 0;
  m_EnergyTurnOff = 0;
  m_lambda = 0.0;
  m_L = 0;
  m_K = 2.0;
  m_freq = 25;
  m_transRange=-1;

  m_modulationName = "default";
  AddModulation(CreateObject<AquaSimModulation>(), "default");
  if (!m_sC)
    m_sC = CreateObject<AquaSimSignalCache>();
  AttachPhyToSignalCache(m_sC, this);

  incPktCounter = 0;	//debugging purposes only
  outPktCounter = 0;
  pktRecvCounter = 0;

  Simulator::Schedule(Seconds(1), &AquaSimPhyCmn::UpdateIdleEnergy, this); //start energy drain
}

AquaSimPhyCmn::~AquaSimPhyCmn(void)
{
  Dispose();
}

TypeId
AquaSimPhyCmn::GetTypeId(void)
{
  static TypeId tid = TypeId("ns3::AquaSimPhyCmn")
    .SetParent<AquaSimPhy>()
    .AddConstructor<AquaSimPhyCmn>()
    .AddAttribute("CPThresh", "Capture Threshold (db), default is 10.0 set as 10.",
      DoubleValue (10),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_CPThresh),
      MakeDoubleChecker<double> ())
    .AddAttribute("CSThresh", "Carrier sense threshold (W), default is 1.559e-11 set as 0.",
      DoubleValue(0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_CSThresh),
      MakeDoubleChecker<double>())
    .AddAttribute("RXThresh", "Receive power threshold (W), default is 3.652e-10 set as 0.",
      DoubleValue(0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_RXThresh),
      MakeDoubleChecker<double>())
    .AddAttribute("PT", "Transmitted signal power (W).",
      DoubleValue(0.2818),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_pT),
      MakeDoubleChecker<double>())
    .AddAttribute("Frequency", "The frequency, default is 25(khz).",
      DoubleValue(25),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_freq),
      MakeDoubleChecker<double>())
    .AddAttribute("L", "System loss default factor.",
      DoubleValue(0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_L),
      MakeDoubleChecker<double>())
    .AddAttribute("K", "Energy spread factor, spherical spreading. Default is 2.0.",
      DoubleValue(2.0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_K),
      MakeDoubleChecker<double>())
    .AddAttribute("TurnOnEnergy", "Energy consumption for turning on the modem (J).",
      DoubleValue(0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_EnergyTurnOn),
      MakeDoubleChecker<double>())
    .AddAttribute("TurnOffEnergy", "Energy consumption for turning off the modem (J).",
      DoubleValue(0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_EnergyTurnOff),
      MakeDoubleChecker<double>())
    .AddAttribute("Preamble", "Duration of preamble.",
      DoubleValue(0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_preamble),
      MakeDoubleChecker<double>())
    .AddAttribute("Trigger", "Duration of trigger.",
      DoubleValue(0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_trigger),
      MakeDoubleChecker<double>())
    .AddAttribute("PTLevel", "Level of transmitted signal power.",
      UintegerValue(0),
      MakeUintegerAccessor(&AquaSimPhyCmn::m_ptLevel),
      MakeUintegerChecker<uint32_t> ())
    .AddAttribute("SignalCache", "Signal cache attached to this node.",
      PointerValue(),
      MakePointerAccessor (&AquaSimPhyCmn::m_sC),
      MakePointerChecker<AquaSimSignalCache>())
    .AddAttribute("NoiseMissProb", "[NOISE dev] probability that an arrival is not detected at all (default 0).",
      DoubleValue(0.0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_noiseMissProb),
      MakeDoubleChecker<double>(0.0, 1.0))
    .AddAttribute("NoiseCrcProb", "[NOISE dev] probability that an otherwise clean reception fails to decode (default 0).",
      DoubleValue(0.0),
      MakeDoubleAccessor(&AquaSimPhyCmn::m_noiseCrcProb),
      MakeDoubleChecker<double>(0.0, 1.0))
    .AddAttribute("PhysChannel", "[PHYS dev] distance-dependent Rayleigh-fading losses inside the reception range (default false).",
      BooleanValue(false), MakeBooleanAccessor(&AquaSimPhyCmn::m_physChannel), MakeBooleanChecker())
    .AddAttribute("PhysSnrRefDb", "[PHYS dev] mean SNR (dB) at the reference distance.",
      DoubleValue(13.0), MakeDoubleAccessor(&AquaSimPhyCmn::m_physSnrRefDb), MakeDoubleChecker<double>())
    .AddAttribute("PhysRefDist", "[PHYS dev] reference distance (m).",
      DoubleValue(1000.0), MakeDoubleAccessor(&AquaSimPhyCmn::m_physRefDist), MakeDoubleChecker<double>(1.0))
    .AddAttribute("PhysSpreadK", "[PHYS dev] spreading factor k of the transmission loss.",
      DoubleValue(1.5), MakeDoubleAccessor(&AquaSimPhyCmn::m_physK), MakeDoubleChecker<double>(0.0))
    .AddAttribute("PhysFreqKhz", "[PHYS dev] carrier frequency (kHz) for the Thorp absorption.",
      DoubleValue(25.0), MakeDoubleAccessor(&AquaSimPhyCmn::m_physFreqKhz), MakeDoubleChecker<double>(0.0))
    .AddAttribute("PhysDetectDb", "[PHYS dev] detection threshold (dB) of the instantaneous SNR.",
      DoubleValue(5.0), MakeDoubleAccessor(&AquaSimPhyCmn::m_physDetectDb), MakeDoubleChecker<double>())
    .AddAttribute("PhysDecodeDb", "[PHYS dev] decoding threshold (dB) of the instantaneous SNR.",
      DoubleValue(10.0), MakeDoubleAccessor(&AquaSimPhyCmn::m_physDecodeDb),
      MakeDoubleChecker<double>())
    .AddTraceSource("Rx", "A packet was receieved.",
      MakeTraceSourceAccessor (&AquaSimPhyCmn::m_rxLogger),
      "ns3::AquaSimPhy::TracedCallback")
    .AddTraceSource("Tx", "A packet was transmitted.",
      MakeTraceSourceAccessor (&AquaSimPhyCmn::m_txLogger),
      "ns3::AquaSimPhy::TracedCallback")
    .AddTraceSource("RxColl", "Count collision on Rx",
      MakeTraceSourceAccessor (&AquaSimPhyCmn::m_rxCollTrace),
      "ns3::AquaSimPhy::TracedCallback")
    ;
  return tid;
}


/*
void
AquaSimPhyCmn::SetAntenna(Ptr<AquaSimAntenna> ant)
{
  m_ant = ant;
}
*/

/*
void
AquaSimPhyCmn::SetMac(Ptr<AquaSimMac> mac)
{
  NS_LOG_FUNCTION(this);
  m_mac = mac;
}*/

void
AquaSimPhyCmn::SetSinrChecker(Ptr<AquaSimSinrChecker> sinrChecker)
{
  m_sinrChecker = sinrChecker;
}

void
AquaSimPhyCmn::SetSignalCache(Ptr<AquaSimSignalCache> sC)
{
  m_sC = sC;
  AttachPhyToSignalCache(m_sC,this);
}

Ptr<AquaSimSignalCache>
AquaSimPhyCmn::GetSignalCache()
{
  return m_sC;
}

void
AquaSimPhyCmn::AddModulation(Ptr<AquaSimModulation> modulation, std::string modulationName)
{
  /**
  * format:  phyobj add-modulation modulation_name modulation_obj
  * the first added modulation scheme will be the default one
  */
  if (modulation == nullptr || modulationName.empty())
    NS_LOG_ERROR("AddModulation NULL value for modulation " << modulation << " or name " << modulationName);
  else if (m_modulations.count(modulationName) > 0)
    NS_LOG_WARN("Duplicate modulations");
  else {
    if (m_modulations.size() == 0) {
      m_modulationName = modulationName;
    }
    m_modulations[modulationName] = modulation;
  }
}

/**
 * update energy for transmitting for duration of P_t
 */
void
AquaSimPhyCmn::UpdateTxEnergy(Time txTime) {
	NS_LOG_FUNCTION(this << "Currently not implemented");
	double startTime = Simulator::Now().GetSeconds(), endTime = Simulator::Now().GetSeconds() + txTime.GetSeconds();

	if (EM() != nullptr) {
		if (startTime >= m_updateEnergyTime) {
			EM()->DecrIdleEnergy(startTime - m_updateEnergyTime);
			m_updateEnergyTime = startTime;
		}
		EM()->DecrTxEnergy(txTime.GetSeconds());
		m_updateEnergyTime = endTime;
	}
	else
		NS_LOG_FUNCTION(this << " No EnergyModel set.");
}


void
AquaSimPhyCmn::UpdateRxEnergy(Time txTime, bool errorFlag) {
  NS_LOG_FUNCTION(txTime);

  double startTime = Simulator::Now().GetSeconds();
  double endTime = startTime + txTime.GetSeconds();

  if (EM() == nullptr) {
    NS_LOG_FUNCTION(this << " No EnergyModel set.");
    return;
  }

  if (startTime > m_updateEnergyTime) {
    EM()->DecrIdleEnergy(startTime - m_updateEnergyTime);
    EM()->DecrRcvEnergy(txTime.GetSeconds());
    m_updateEnergyTime = endTime;
  }
  else{
    /* In this case, this device is receiving some other packet*/
    if (endTime > m_updateEnergyTime && errorFlag)
    {
      EM()->DecrRcvEnergy(endTime - m_updateEnergyTime);
      m_updateEnergyTime = endTime;
    }
  }


  if (EM()->GetEnergy() <= 0) {
    EM()->SetEnergy(-1);
    //GetNetDevice()->LogEnergy(0);
    //NS_LOG_INFO("AquaSimPhyCmn::UpdateRxEnergy: -t " << Simulator::Now().GetSeconds() <<
      //" -n " << GetNetDevice()->GetAddress() << " -e 0");
  }
}

void
AquaSimPhyCmn::UpdateIdleEnergy()
{
  if (!m_PoweredOn || EM() == nullptr )
    return;

  if (Simulator::Now().GetSeconds() > m_updateEnergyTime && m_PoweredOn) {
    EM()->DecrIdleEnergy(Simulator::Now().GetSeconds() - m_updateEnergyTime);
    m_updateEnergyTime = Simulator::Now().GetSeconds();
  }

  // log device energy
  if (EM()->GetEnergy() > 0) {
    //GetNetDevice()->LogEnergy(1);
    //NS_LOG_INFO("AquaSimPhyCmn::UpdateRxEnergy: -t " << Simulator::Now().GetSeconds() <<
      //" -n " << GetNetDevice()->GetAddress() << " -e " << EM()->GetEnergy());
  }
  else {
    //GetNetDevice()->LogEnergy(0);
    //NS_LOG_INFO("AquaSimPhyCmn::UpdateRxEnergy: -t " << Simulator::Now().GetSeconds() <<
      //" -n " << GetNetDevice()->GetAddress() << " -e 0");
  }

  Simulator::Schedule(Seconds(1), &AquaSimPhyCmn::UpdateIdleEnergy, this);
}

bool
AquaSimPhyCmn::Decodable(double noise, double ps) {
  double epsilon = 1e-6;	//accuracy for float comparison

  if (ps < m_RXThresh) //signal is too weak
    return false;

  if (fabs(noise) <  epsilon) {
    //avoid being divided by 0 when calculating SINR
    return true;
  }

  return m_sinrChecker->Decodable(ps / noise);
}

/**
* stamp the packet with information required by channel
* different channel model may require different information
* overload this method if needed
*/
Ptr<Packet>
AquaSimPhyCmn::StampTxInfo(Ptr<Packet> p)
{
  AquaSimPacketStamp pstamp;
//  std::cout << "PT VALUE:" << m_pT << "\n";
  pstamp.SetPt(m_pT);

  pstamp.SetPr(m_lambda);
  pstamp.SetFreq(m_freq);
  // Disable this for mac_routing dev
//  pstamp.SetPt(m_powerLevels[m_ptLevel]);
  //
  pstamp.SetTxRange(m_transRange);
  //pstamp.SetModName(m_modulationName);

  MacHeader mach;
  AquaSimHeader ash;

  p->RemoveHeader(ash);
  p->RemoveHeader(mach);

  // Set Tx power to pstamp for mac_routing dev
  // Set the current transmission range as well, to separate the collision domains
  if (mach.GetDemuxPType() == MacHeader::UWPTYPE_MAC_LIBRA)
  {
	  MacLibraHeader mac_libra_h;

	  p->RemoveHeader(mac_libra_h);

	  pstamp.SetPt(mac_libra_h.GetTxPower());
//	  std::cout << "TX POWER VALUE:" << mac_libra_h.GetTxPower() << "\n";

	  // Skip INIT messages
	  if (mac_libra_h.GetPType() != 4)
	  {
//		  std::cout << "TX RANGE: " << mac_libra_h.GetNextHopDistance() << "\n";
		  pstamp.SetTxRange(mac_libra_h.GetNextHopDistance());
	  }

	  // Experimental !!!
//	  EM()->SetTxPower(mac_libra_h.GetTxPower() - 100);
	  EM()->SetTxPower(mac_libra_h.GetTxPower());
	  ///
	  p->AddHeader(mac_libra_h);
  }
  else
  {
	  // EXPERIMENTAL !!! Consider the tx power in EM()
	  EM()->SetTxPower(m_pT);
  }

  p->AddHeader(mach);
  p->AddHeader(ash);

  p->AddHeader(pstamp);
  return p;
}

/**
* we will cache the incoming packet in phy layer
* and send it to MAC layer after receiving the entire one
*/
bool
AquaSimPhyCmn::Recv(Ptr<Packet> p)
{
  NS_LOG_FUNCTION(this << p << "at time" << Simulator::Now().GetSeconds() << " on node " << GetNetDevice()->GetAddress());

  /*std::cout << "\nPhyCmn: @Recv check:\n";
  p->Print(std::cout);
  std::cout << "\n";*/

  AquaSimPacketStamp pstamp;
  AquaSimHeader asHeader;
  p->RemoveHeader(pstamp);
  p->PeekHeader(asHeader);
  p->AddHeader(pstamp);

  //NS_LOG_DEBUG ("direction=" << asHeader.GetDirection());

  if (asHeader.GetDirection() == AquaSimHeader::DOWN) {
    NS_LOG_DEBUG("Phy_Recv DOWN. Pkt counter(" << outPktCounter++ << ") on node(" <<
		 GetNetDevice()->GetAddress() << ")");
    PktTransmit(p);
  }
  else {
    if (asHeader.GetDirection() != AquaSimHeader::UP) {
      NS_LOG_WARN("Direction for pkt-flow not specified, "
	      "sending pkt up the stack on default.");
    }
    NS_LOG_DEBUG("Phy_Recv UP. Pkt counter(" << incPktCounter++ << ") on node(" <<
		 GetNetDevice()->GetAddress() << ")");
    p = PrevalidateIncomingPkt(p);

    if (p != nullptr) {
      //put the packet into the incoming queue
      m_sC->AddNewPacket(p);
    }
  }
  return true;
}

bool AquaSimPhyCmn::MatchFreq(double freq)
{
  double epsilon = 1e-6;	//accuracy for float comparison

  return std::fabs(freq - m_freq) < epsilon;
}

/**
* This function pre-validate a incoming packet,
* it checks if this reception fails because of a hardware issue
* meanwhile, we update the energy consumption on this node.
*
* @param p the received packet
* @return  NULL if this packet cannot be received even if it cannot be decoded
* 			p would be freed and set to NULL in this case
* 			otherwise, return p
*/
Ptr<Packet>
AquaSimPhyCmn::PrevalidateIncomingPkt(Ptr<Packet> p)
{
  NS_LOG_FUNCTION(this << p);

  AquaSimPacketStamp pstamp;
  AquaSimHeader asHeader;
  p->RemoveHeader(pstamp);
  p->RemoveHeader(asHeader);
  NS_LOG_DEBUG ("TxTime=" << asHeader.GetTxTime());
  Time txTime = asHeader.GetTxTime();

  if (GetNetDevice()->FailureStatus()) {
    NS_LOG_WARN("AquaSimPhyCmn: nodeId=" << GetNetDevice()->GetNode()->GetId() << " fails!\n");
    p = 0;
    return NULL;
  }

  if (!MatchFreq(pstamp.GetFreq())) {
    NS_LOG_WARN("AquaSimPhyCmn: Cannot match freq(" << pstamp.GetFreq() << ") on node(" <<
		GetNetDevice()->GetNode() << ")");
    p = 0;
    return NULL;
  }

  if (m_noiseMissProb > 0 && NoiseDraw () < m_noiseMissProb)   // [NOISE dev] arrival not detected: no record, no effect
    {
      NS_LOG_UNCOND ("[NOISEEVAL] node=" << AquaSimAddress::ConvertFrom (GetNetDevice ()->GetAddress ()).GetAsInt ()
                     << " t=" << Simulator::Now ().GetSeconds () << " fate=MISS");
      return NULL;
    }

  if (m_physChannel)   // [PHYS dev] fading: not detected (no record, no effect) or detected but undecodable
    {
      MacHeader machP;
      p->PeekHeader (machP);
      if (PhysFate (p, machP.GetSA ().GetAsInt ()) == 1)
        {
          return NULL;
        }
    }

  // DISABLE THIS FOR PURE MAC TESTS
  /**
  * any packet error set here result from that a packet
  * cannot be detected by the modem, so modem's status doesn't receive
  */
//  if ((EM() && EM()->GetEnergy() <= 0) || GetNetDevice()->GetTransmissionStatus() == SLEEP
//				      || GetNetDevice()->GetTransmissionStatus() == SEND
//              || GetNetDevice()->GetTransmissionStatus() == RECV /* possible collision */
//				      || pstamp.GetPr() < m_RXThresh)
  if ((EM() && EM()->GetEnergy() <= 0) || GetNetDevice()->GetTransmissionStatus() == RECV /* possible collision */
				      || pstamp.GetPr() < m_RXThresh)
  {
    /**
    * p still can pass since its signal may affect other packets
    * when this node wake up or start to receive other packets
    */
    NS_LOG_DEBUG("PrevalidateIncomingPkt: packet error");
    asHeader.SetErrorFlag(true);
    // Set the collision flag to true as well
    m_collision_flag = true;
    m_rxCollTrace();
  }
  else {
      GetNetDevice()->SetTransmissionStatus(RECV);
      //SetPhyStatus(PHY_RECV);
      //finish recv packet
      Simulator::Schedule(CalcTxTime(asHeader.GetSize()),&AquaSimNetDevice::SetTransmissionStatus,GetNetDevice(),NIDLE);
  }

  UpdateRxEnergy(txTime, (bool)asHeader.GetErrorFlag());

  MacHeader mach;
  p->PeekHeader(mach);
  if (asHeader.GetErrorFlag ())  // [PHYOBS] logging only: arrival undecodable from its start
    {
      PhyFateLog (AquaSimAddress::ConvertFrom (GetNetDevice ()->GetAddress ()).GetAsInt (), Simulator::Now (),
                  CalcTxTime (asHeader.GetSize ()), false, mach.GetSA ().GetAsInt (), p->GetUid ());
    }
  if(mach.GetDemuxPType() == MacHeader::UWPTYPE_LOC) {
    GetNetDevice()->GetMacLoc()->SetPr(pstamp.GetPr());
  }

	// Get recv power for mac_routing dev
	if (mach.GetDemuxPType() == MacHeader::UWPTYPE_MAC_LIBRA)
	{
		MacLibraHeader mac_libra_h;

		p->RemoveHeader(mach);
		p->RemoveHeader(mac_libra_h);

		mac_libra_h.SetRxPower(pstamp.GetPr());

		p->AddHeader(mac_libra_h);
		p->AddHeader(mach);
	}

  p->AddHeader(asHeader);
  //p->AddHeader(pstamp); no longer needed.

  // If the packet is not marked as collided (error flag is false), then delay the packet on the TxTime, to make sure that no other packets cause
  // collisions to this packet. If some packets appear within the TxTime delay interval of the given packet, then mark it as collided as well.
  if (asHeader.GetErrorFlag() == false)
  {
    m_collision_flag = false;
    Simulator::Schedule(CalcTxTime(asHeader.GetSize()),&AquaSimPhyCmn::CollisionCheck, this, p->Copy());
    return NULL;
  }

  return p;
}

/**
* pass packet p to channel
*/
bool
AquaSimPhyCmn::PktTransmit(Ptr<Packet> p, int channelId) {
  NS_LOG_FUNCTION(this << p);

  AquaSimPacketStamp pstamp;
  AquaSimHeader asHeader;
  p->RemoveHeader(pstamp);  //awkward but for universal encapsulation.
  p->PeekHeader(asHeader);

  if (GetNetDevice()->FailureStatus()) {
    NS_LOG_WARN("AquaSimPhyCmn nodeId=" << GetNetDevice()->GetNode()->GetId() << " fails!\n");
    p = 0;
    return false;
  }

  if (GetNetDevice()->GetTransmissionStatus() == SLEEP || (EM() != nullptr && EM()->GetEnergy() <= 0))
  {
    NS_LOG_DEBUG("Unable to reach phy layer (sleep/disable)");
    p = 0;
    return false;
  }

  switch (GetNetDevice()->GetTransmissionStatus()){
  case SEND:
    UpdateTxEnergy(asHeader.GetTxTime());
    break;
  case NIDLE:
    /*
     * Something went wrong here...
     */
    NS_LOG_WARN("AquaSimPhyCmn node(" << GetNetDevice()->GetNode() << "," <<  GetNetDevice()->GetNode()->GetId()
		<< "):mac forgot to change the status at time " << Simulator::Now());
    return false;
    break;
  case SLEEP:
    NS_LOG_WARN("AquaSimPhyCmn node(" << GetNetDevice()->GetNode()->GetId() << ") is sleeping! (dropping pkt)");
    return false;
    break;
  default:
    NS_LOG_WARN("AquaSimPhyCmn: wrong status (dropping pkt)");
    return false;
  }

  /*
  *  Stamp the packet with the interface arguments
  */
  StampTxInfo(p);

  Time txSendDelay = this->CalcTxTime(asHeader.GetSize(), &m_modulationName );
  Simulator::Schedule(txSendDelay, &AquaSimNetDevice::SetTransmissionStatus, GetNetDevice(), NIDLE);
  //Simulator::Schedule(txSendDelay, &AquaSimPhyCmn::SetPhyStatus, this, PHY_IDLE);
  /**
  * here we simulate multi-channel (different frequencies),
  * not multiple tranceiver, so we pass the packet to channel_ directly
  * p' uw_txinfo_ carries channel frequency information
  *
  * NOTE channelId must be set by upper layer and AquaSimPhyCmn::Recv() should be edited accordingly.
  */
  NotifyTx(p);
  m_txLogger(p, m_sC->GetNoise());
  return m_channel.at(channelId)->Recv(p, this);
}

/**
* send packet to upper layer, supposed to be MAC layer,
* but actually go to any specificed module.
*/
void
AquaSimPhyCmn::SendPktUp(Ptr<Packet> p)
{
  NS_LOG_FUNCTION(this);
  AquaSimHeader ash;
  MacHeader mach;
	p->RemoveHeader(ash);
  p->PeekHeader(mach);
  p->AddHeader(ash);

  NotifyRx(p);
  m_rxLogger(p, m_sC->GetNoise());

  //This can be shifted to within the switch to target specific packet types.
  if (GetNetDevice()->IsAttacker()){
    GetNetDevice()->GetAttackModel()->Recv(p);
    return;
  }

  switch (mach.GetDemuxPType()){
  case MacHeader::UWPTYPE_OTHER:
    if(m_device->MacEnabled())
      if (!GetMac()->RecvProcess(p))
        NS_LOG_DEBUG(this << "Mac Recv error");
    break;

  // Add case for MAC_LIBRA mac type
  case MacHeader::UWPTYPE_MAC_LIBRA:
    if(m_device->MacEnabled())
      if (!GetMac()->RecvProcess(p))
        NS_LOG_DEBUG(this << "Mac Recv error");
    break;

  case MacHeader::UWPTYPE_LOC:
    GetNetDevice()->GetMacLoc()->Recv(p);
    break;
  case MacHeader::UWPTYPE_SYNC:
    GetNetDevice()->GetMacSync()->RecvSync(p);
    break;
  case MacHeader::UWPTYPE_SYNC_BEACON:
    GetNetDevice()->GetMacSync()->RecvSyncBeacon(p);
    break;
  case MacHeader::UWPTYPE_NDN:
    GetNetDevice()->GetNamedData()->Recv(p);
    break;
  default:
    NS_LOG_DEBUG("SendPKtUp: Something went wrong.");
  }
}

/**
* process packet with signal cache, looking for collisions and SINR
*/
void
AquaSimPhyCmn::SignalCacheCallback(Ptr<Packet> p) {
  NS_LOG_FUNCTION(this << p);
  NS_LOG_DEBUG("PhyCmn::SignalCacheCallback: device(" << GetNetDevice()->GetAddress()
            << ") p_id:" << p->GetUid() << " at:" << Simulator::Now().GetSeconds()<<"\n");
  //TODO check for packet collision at signal cache before calling this

  AquaSimHeader asHeader;
  p->RemoveHeader(asHeader);
  asHeader.SetTxTime(Seconds(0.01));	//arbitrary processing time here
  p->AddHeader(asHeader);

  pktRecvCounter++; //debugging...

  SendPktUp(p);
}

void
AquaSimPhyCmn::PowerOn() {
  NS_LOG_FUNCTION(this);

  if (GetNetDevice()->GetTransmissionStatus() == DISABLE)
    NS_LOG_FUNCTION(this << " Node " << GetNetDevice()->GetNode() << " is disabled.");
  else
  {
    m_PoweredOn = true;
    GetNetDevice()->SetTransmissionStatus(NIDLE);
    //SetPhyStatus(PHY_IDLE);
    if (EM() != nullptr) {
	    //minus the energy consumed by power on
	    EM()->SetEnergy(std::max(0.0, EM()->GetEnergy() - m_EnergyTurnOn));
	    m_updateEnergyTime = std::max(Simulator::Now().GetSeconds(), m_updateEnergyTime);
    }
  }
}

void
AquaSimPhyCmn::PowerOff() {
  NS_LOG_FUNCTION(this);

  if (GetNetDevice()->GetTransmissionStatus() == DISABLE)
    NS_LOG_FUNCTION(this << " Node " << GetNetDevice()->GetNode() << " is disabled.");
  else
  {
    m_PoweredOn = false;
    GetNetDevice()->SetTransmissionStatus(SLEEP);
    //SetPhyStatus(PHY_SLEEP);
    if (EM() == nullptr)
	    return;


    //minus the energy consumed by power off
    EM()->SetEnergy(std::max(0.0, EM()->GetEnergy() - m_EnergyTurnOff));

    if (Simulator::Now().GetSeconds() > m_updateEnergyTime) {
      EM()->DecrIdleEnergy(Simulator::Now().GetSeconds() - m_updateEnergyTime);
      m_updateEnergyTime = Simulator::Now().GetSeconds();
    }
  }
}

bool
AquaSimPhyCmn::IsPoweredOn() {
  return m_PoweredOn;
}

void
AquaSimPhyCmn::Dump(void) const
{
  NS_LOG_DEBUG("AquaSimPhyCmn Dump: Channel_default(" << m_channel.at(0) << ") " <<
	       "Pt(" << m_pT << ") " <<
	       //"Gt(" << m_ant->GetTxGain(0, 0, 0, m_lambda) << ") " <<
	       "lambda(" << m_lambda << ") " <<
	       "L(" << m_L << ")\n");
}

void
AquaSimPhyCmn::StatusShift(double txTime) {
  double endTime = Simulator::Now().GetSeconds() + txTime;
  /*  The receiver is receiving a packet when the
  transmitter begins to transmit a data.
  We assume the half-duplex mode, the transmitter
  stops the receiving process and begins the sending
  process.
  */
  if (m_updateEnergyTime < endTime)
  {
    double overlapTime = m_updateEnergyTime - Simulator::Now().GetSeconds();
    double actualTxTime = endTime - m_updateEnergyTime;
    EM()->DecrEnergy(overlapTime, EM()->GetTxPower() - EM()->GetRxPower());
    EM()->DecrTxEnergy(actualTxTime);
    m_updateEnergyTime = endTime;
  }
  else {
    double overlapTime = txTime;
    EM()->DecrEnergy(overlapTime, EM()->GetTxPower() - EM()->GetRxPower());
  }
}

/**
* @para ModName the name of selected modulation scheme
*	@return     NULL if ModName cannot be found in m_modulations
*	@return		a pointer to the corresponding AquaSimModulation obj
*/
Ptr<AquaSimModulation>
AquaSimPhyCmn::Modulation(std::string * modName) {
  if (m_modulations.size() == 0) {
    NS_LOG_WARN("No modulations\n");
    return NULL;
  }
  else if (modName == NULL) {
    modName = &m_modulationName;
    auto pos = m_modulations.find(*modName);
    if (m_modulations.end() != pos) {
      return pos->second;
    }
    else {
      NS_LOG_WARN("Failed to locate modulation " << modName->c_str() << "\n");
      return NULL;
    }
  }
  return NULL;
}

void
AquaSimPhyCmn::EnergyDeplete() {
  //NS_LOG_FUNCTION(this);
  //NS_LOG_DEBUG("Energy is depleted on node " << GetNetDevice()->GetNode());

  //TODO fix energy model and then allow this   SetPhyStatus(PHY_DISABLE);
}

/**
 * calculate transmission time of a packet of size pktsize
 * we consider the preamble
*/
Time
AquaSimPhyCmn::CalcTxTime (uint32_t pktSize, std::string * modName)
{
  //NS_ASSERT(modName == NULL);
  return Time::FromDouble(m_modulations.find(m_modulationName)->second->TxTime(pktSize*8), Time::S)
      + Time::FromInteger(Preamble(), Time::S);
}

double
AquaSimPhyCmn::CalcPktSize (double txTime, std::string * modName)
{
  return Modulation(modName)->PktSize (txTime - Preamble()) / 8.;
}

int
AquaSimPhyCmn::PktRecvCount()
{
  return pktRecvCounter;
}

void AquaSimPhyCmn::DoDispose()
{
  NS_LOG_FUNCTION(this);
  m_sC->Dispose();
  m_sC=0;
  m_sinrChecker=0;
  for (std::map<const std::string, Ptr<AquaSimModulation> >::iterator it=m_modulations.begin(); it!=m_modulations.end(); ++it)
    it->second=0;
  AquaSimPhy::DoDispose();
}

void AquaSimPhyCmn::SetTransRange(double range)
{
  NS_LOG_FUNCTION(this);
  m_transRange = range;
}

double AquaSimPhyCmn::GetTransRange()
{
  return m_transRange;
}

// Check collision status of the first received packet when net_device was in IDLE state
void 
AquaSimPhyCmn::CollisionCheck(Ptr<Packet> packet)
{
  AquaSimHeader asHeader;
  packet->RemoveHeader(asHeader);
  // If some packets were receved during the TxTime of the original packet, then mark it as collided as well
  //put the packet into the incoming queue  
  AquaSimPhysCrcTag physTag;   // [PHYS dev] always removed here, whatever the collision state
  bool physCrc = packet->RemovePacketTag (physTag);
  bool noiseCrc = (!m_collision_flag && m_noiseCrcProb > 0 && NoiseDraw () < m_noiseCrcProb);   // [NOISE dev]
  noiseCrc = noiseCrc || (!m_collision_flag && physCrc);   // [PHYS dev]
  asHeader.SetErrorFlag(m_collision_flag || noiseCrc);
  if (noiseCrc)
    {
      NS_LOG_UNCOND ("[NOISEEVAL] node=" << AquaSimAddress::ConvertFrom (GetNetDevice ()->GetAddress ()).GetAsInt ()
                     << " t=" << Simulator::Now ().GetSeconds () << " fate=CRC");
    }
  {  // [PHYOBS] logging only: final fate of an arrival accepted at its start (arrival start = now - transmit time)
    MacHeader mach;
    packet->PeekHeader (mach);
    Time dur = CalcTxTime (asHeader.GetSize ());
    PhyFateLog (AquaSimAddress::ConvertFrom (GetNetDevice ()->GetAddress ()).GetAsInt (), Simulator::Now () - dur, dur,
                !(m_collision_flag || noiseCrc), mach.GetSA ().GetAsInt (), packet->GetUid ());
  }
  // Put the net device in RECV state immediately, if the net device was receiving packets after the original one, within the TxTime delay
  if (m_collision_flag == true)
  {
    GetNetDevice()->SetTransmissionStatus(RECV);
    // Schedule the transition to IDLE state as well. Otherwise, the net device will stuck in RECV state forever.
    Simulator::Schedule(CalcTxTime(asHeader.GetSize()), &AquaSimNetDevice::SetTransmissionStatus, GetNetDevice(), NIDLE);
  }

  packet->AddHeader(asHeader);

  m_sC->AddNewPacket(packet);
}

double
AquaSimPhyCmn::PhysTl (double d) const   // [PHYS dev] transmission loss (dB): spreading + Thorp absorption
{
  double f2 = m_physFreqKhz * m_physFreqKhz;
  double a = 0.11 * f2 / (1 + f2) + 44 * f2 / (4100 + f2) + 2.75e-4 * f2 + 0.003;   // dB/km
  return 10 * m_physK * std::log10 (std::max (d, 1.0)) + a * d / 1000.0;
}

int
AquaSimPhyCmn::PhysFate (Ptr<Packet> p, uint32_t sa)   // [PHYS dev]
{
  if (g_addrNode.empty ())
    {
      for (NodeList::Iterator it = NodeList::Begin (); it != NodeList::End (); ++it)
        {
          for (uint32_t k = 0; k < (*it)->GetNDevices (); ++k)
            {
              Ptr<AquaSimNetDevice> dev = DynamicCast<AquaSimNetDevice> ((*it)->GetDevice (k));
              if (dev)
                {
                  g_addrNode[AquaSimAddress::ConvertFrom (dev->GetAddress ()).GetAsInt ()] = *it;
                }
            }
        }
    }
  std::map<uint32_t, Ptr<Node> >::iterator s = g_addrNode.find (sa);
  NS_ABORT_MSG_IF (s == g_addrNode.end (), "[PHYS dev] unknown sender address " << sa);
  double d = s->second->GetObject<MobilityModel> ()->GetDistanceFrom (GetNetDevice ()->GetNode ()->GetObject<MobilityModel> ());
  if (!m_physRv)
    {
      m_physRv = CreateObject<UniformRandomVariable> ();
      m_physRv->SetStream (3000000 + GetNetDevice ()->GetNode ()->GetId ());
    }
  double meanDb = m_physSnrRefDb + PhysTl (m_physRefDist) - PhysTl (d);
  double x = -std::log (1.0 - m_physRv->GetValue ());   // Exp(1): Rayleigh-fading power gain
  double snrDb = x > 0 ? meanDb + 10 * std::log10 (x) : -1e300;
  int fate = snrDb < m_physDetectDb ? 1 : (snrDb < m_physDecodeDb ? 2 : 0);
  NS_LOG_UNCOND ("[PHYSEVAL] node=" << AquaSimAddress::ConvertFrom (GetNetDevice ()->GetAddress ()).GetAsInt ()
                 << " t=" << Simulator::Now ().GetSeconds () << " tx=" << sa << " d=" << d << " mean=" << meanDb
                 << " snr=" << snrDb << " fate=" << (fate == 0 ? "OK" : (fate == 1 ? "MISS" : "CRC")));
  if (fate == 2)
    {
      p->AddPacketTag (AquaSimPhysCrcTag ());
    }
  return fate;
}

double
AquaSimPhyCmn::NoiseDraw (void)   // [NOISE dev] created lazily: runs with both probabilities 0 allocate no random stream
{
  if (!m_noiseRv)
    {
      m_noiseRv = CreateObject<UniformRandomVariable> ();
      m_noiseRv->SetStream (2000000 + GetNetDevice ()->GetNode ()->GetId ());
    }
  return m_noiseRv->GetValue ();
}

int64_t
AquaSimPhyCmn::AssignStreams (int64_t stream)
{
  NS_LOG_FUNCTION (this << stream);
  return 0;
}
