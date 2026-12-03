import { ExternalLink } from "lucide-react";

// A plain link to a third-party site. Nothing from MUJ INTURNS (profile, resume, role) is sent to it:
// the browser just opens their home page in a new tab. That is deliberate: resumes are personal data and
// we do not control what that site does with what you paste. It is not part of this platform and we have
// not tested or endorsed it.
const TOOL_URL = "https://tailormyresume.in/";

export default function ExternalResumeTool() {
  return (
    <div className="rounded-xl border border-[#d8d0c8] bg-[#faf8f5] p-3 text-xs text-[#605850]">
      <a
        href={TOOL_URL}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-1.5 font-semibold text-[#c2652a] hover:underline"
      >
        Tailor this resume (external site) <ExternalLink className="w-3.5 h-3.5" aria-hidden />
      </a>
      <p className="mt-1">
        External tool, not part of MUJ INTURNS and not reviewed by us. Nothing is sent from this site. Do not paste
        anything you would not share publicly, and check any rewritten text is true before using it.
      </p>
    </div>
  );
}
