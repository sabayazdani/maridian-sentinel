import { redirect } from "next/navigation";

// The Vercel root redirects to the pitch presentation, which is the
// portfolio-visible artifact for this project. The live demo is reachable
// from the pitch's "Try the demo" buttons.
export default function Home() {
  redirect("/pitch/index.html");
}
