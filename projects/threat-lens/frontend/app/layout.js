import "./styles.css";

export const metadata = {
  title: "ThreatLens | Intelligence Workbench",
  description: "Local cyber threat intelligence from the CISA KEV collection pipeline.",
};

export default function RootLayout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
