import Link from "next/link";
import { Briefcase, FileText, Building2, Layers, ArrowRight } from "lucide-react";

// Server component: static copy only. Nothing here claims a number the project has not measured.
const FEATURES = [
  {
    icon: <Briefcase className="w-5 h-5" />,
    title: "Skill match you can inspect",
    body: "Every role shows cosine and coverage scores, the skills you have, and the core skills you are missing. The tier comes from one score; both are always visible.",
  },
  {
    icon: <Layers className="w-5 h-5" />,
    title: "Course-linked skills",
    body: "Courses you have taken count toward skills, so a student does not have to retype what the syllabus already covers.",
  },
  {
    icon: <FileText className="w-5 h-5" />,
    title: "Resume analysis, you decide",
    body: "Upload a PDF resume to see which skills it mentions and how close its wording is to a role. Suggested skills are never added without your confirmation.",
  },
  {
    icon: <Building2 className="w-5 h-5" />,
    title: "Companies see applicants only",
    body: "Companies post roles and review the students who applied, each with a frozen copy of the match at the time of applying. They never browse the full student list.",
  },
];

const LIMITS = [
  "Skills are self-reported or taken from a resume. Nothing here verifies them.",
  "Scoring weights have not been validated against real hiring outcomes.",
  "No pilot with students or companies has been run; there are no accuracy or placement figures.",
  "Company accounts are not verified, and this is a prototype.",
];

export default function HomePage() {
  return (
    <div className="w-full bg-[#FAF8F5] flex flex-col">
      <section className="pt-14 pb-14 px-4 sm:px-6 lg:px-8 border-b border-[#d8d0c8]/70">
        <div className="max-w-4xl mx-auto text-center space-y-6">
          <div className="inline-flex items-center px-3 py-1.5 rounded-full bg-[#fbe8d8] border border-[#f0a878]/60 text-[#401a08] text-xs font-semibold">
            PBL-3 student project · prototype
          </div>
          <h1 className="text-3xl sm:text-5xl font-bold font-headline text-[#2A2421] tracking-tight leading-[1.15]">
            Internship matching that starts from{" "}
            <span className="text-[#c2652a]">what you have studied</span>.
          </h1>
          <p className="text-base sm:text-lg text-[#605850] max-w-2xl mx-auto leading-relaxed">
            Students are matched to internship roles by skills, courses, projects and resume text, with the
            reasons shown. Companies review the applicants who chose their roles.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link href="/auth" className="px-6 py-3.5 rounded-xl bg-[#c2652a] hover:bg-[#b05721] text-white font-bold text-sm shadow-md flex items-center gap-2">
              <span>Sign in or register</span> <ArrowRight className="w-4 h-4" aria-hidden />
            </Link>
          </div>
        </div>
      </section>

      <section className="py-12 px-4 sm:px-6 lg:px-8">
        <div className="max-w-6xl mx-auto grid grid-cols-1 sm:grid-cols-2 gap-5">
          {FEATURES.map((f) => (
            <div key={f.title} className="bg-white rounded-2xl border border-[#d8d0c8]/70 p-5 shadow-xs">
              <div className="w-9 h-9 rounded-lg bg-[#fbe8d8] text-[#c2652a] grid place-items-center mb-3">{f.icon}</div>
              <h2 className="font-bold text-[#2A2421] mb-1">{f.title}</h2>
              <p className="text-sm text-[#605850] leading-relaxed">{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="pb-12 px-4 sm:px-6 lg:px-8">
        <div className="max-w-6xl mx-auto bg-[#f6f0e8] border border-[#d8d0c8]/70 rounded-2xl p-6">
          <h2 className="font-bold text-[#2A2421] mb-2">What this prototype does not claim</h2>
          <ul className="list-disc pl-5 space-y-1 text-sm text-[#605850]">
            {LIMITS.map((l) => (
              <li key={l}>{l}</li>
            ))}
          </ul>
        </div>
      </section>

      <footer className="border-t border-[#d8d0c8]/70 py-6 px-4 text-center text-xs text-[#605850]">
        MUJ INTURNS is a course project by Priyanshu, Aryan Pandey and Abhinendra Singh. It is not an official
        service of Manipal University Jaipur.
      </footer>
    </div>
  );
}
