export type CloudResource = {
  id:string; provider:string; service:string; category:string; pricing_model:string;
  free_limit:string; region:string; billing_required:number; idle_policy:string;
  portability:string; source_url:string; verified_at:string; notes:string;
};
export type ResourceScore = {
  resource:CloudResource; score:number; breakdown:{pricing:number;billing:number;region:number;idle:number;portability:number;evidence:number};
  strengths:string[]; risks:string[];
};
function evidenceAgeDays(value:string, now:Date):number|null {
  const date=new Date(value);
  if (!value || !Number.isFinite(date.getTime())) return null;
  return Math.max(0,(now.getTime()-date.getTime())/86400000);
}
export function scoreCloudResource(resource:CloudResource, now=new Date()):ResourceScore {
  const pricing=resource.pricing_model==="always_free"?30:resource.pricing_model==="trial_credit"?12:resource.pricing_model==="paid"?0:5;
  const billing=Number(resource.billing_required)===1?4:10;
  const region=resource.region?.trim()?15:0;
  const idle=resource.idle_policy?.trim()?10:0;
  const portability=resource.portability?.trim()?15:0;
  const age=evidenceAgeDays(resource.verified_at,now);
  const evidence=age===null?0:age<=90?20:age<=180?12:age<=365?6:0;
  const breakdown={pricing,billing,region,idle,portability,evidence};
  const score=Object.values(breakdown).reduce((sum,value)=>sum+value,0);
  const strengths:string[]=[];
  const risks:string[]=[];
  if(pricing===30) strengths.push("Recorded as an always-free quota");
  if(billing===10) strengths.push("No billing-account requirement recorded");
  if(region) strengths.push("Region/availability documented");
  if(idle) strengths.push("Idle or reclamation policy documented");
  if(portability) strengths.push("Portability notes documented");
  if(evidence===20) strengths.push("Evidence verified within 90 days");
  if(resource.pricing_model==="trial_credit") risks.push("Trial or credits are temporary, not a durable free tier");
  if(resource.pricing_model==="paid") risks.push("Paid service: owner must confirm budget and billing");
  if(resource.pricing_model==="unknown") risks.push("Pricing model is unverified");
  if(billing===4) risks.push("Billing account is required");
  if(!region) risks.push("Region/availability is missing");
  if(!idle) risks.push("Idle/reclamation policy is missing");
  if(!portability) risks.push("Portability/export details are missing");
  if(evidence===0) risks.push("Evidence date is missing, invalid, or older than one year");
  else if(evidence<20) risks.push("Evidence should be rechecked before relying on it");
  return {resource,score,breakdown,strengths,risks};
}
export function buildContinuityPlan(resources:CloudResource[],objective:string,now=new Date()) {
  const ranked=resources.map(resource=>scoreCloudResource(resource,now)).sort((a,b)=>b.score-a.score||a.resource.provider.localeCompare(b.resource.provider));
  const primary=ranked[0]||null;
  const backup=primary?ranked.find(item=>item.resource.category===primary.resource.category&&item.resource.provider.toLowerCase()!==primary.resource.provider.toLowerCase())||null:null;
  const gaps:string[]=[];
  if(!primary) gaps.push("No candidate resources were selected.");
  if(primary&&!backup) gaps.push("No selected independent-provider backup exists for the primary resource category.");
  if(ranked.some(item=>item.risks.length)) gaps.push("At least one candidate has missing, stale, temporary, or billing-related evidence.");
  const steps=[
    "Owner verifies current provider pricing, quotas, regions, terms, data export and recovery limits from each linked official source.",
    "Owner defines the data to back up, encryption and retention rules, recovery-point objective (RPO), and recovery-time objective (RTO).",
    primary?"Treat "+primary.resource.provider+" / "+primary.resource.service+" as the leading candidate for "+primary.resource.category+", subject to the evidence gaps above.":"Select and verify a primary resource before designing a recovery sequence.",
    backup?"Validate "+backup.resource.provider+" / "+backup.resource.service+" as a separate-provider standby for "+primary!.resource.category+"; test restore compatibility before depending on it.":"Add and validate a second provider in the same category before claiming provider-level redundancy.",
    "Run a documented restore drill in an owner-approved test environment; record measured recovery time and data loss.",
    "Only after the owner reviews the plan, separately approve any account creation, spending, data transfer, DNS change, deployment, or production failover."
  ];
  return {
    objective:objective.trim(),generated_at:now.toISOString(),method:"Deterministic evidence-completeness score (0-100), not a performance benchmark or guarantee.",
    scoring:{pricing:30,billing:10,region:15,idle_policy:10,portability:15,evidence_freshness:20,evidence_freshness_bands:"<=90 days:20; <=180:12; <=365:6; missing/older:0"},
    ranked,primary,backup,gaps,steps,
    limitations:["Scores only reflect owner-entered fields; claims are not independently verified by this calculation.","No live uptime, latency, capacity, legal, security, or provider status checks are performed.","This plan does not provision, migrate, copy, fail over, change DNS, spend money, or contact providers."]
  };
}
