// All dashboard CSS as one string, attached to the Shadow DOM by content/mount.tsx.
// Each stylesheet lives next to its component; add new ones here.
import base from "./base.css?inline";
import ui from "../components/ui/ui.css?inline";
import charts from "../charts/charts.css?inline";
import mascot from "../components/Mascot/Mascot.css?inline";
import dashboard from "../components/Dashboard/Dashboard.css?inline";
import pages from "../pages/pages.css?inline";

export const stylesheet = [base, ui, charts, mascot, dashboard, pages].join("\n");
