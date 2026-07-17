import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";
import { createDemoHarness } from "./demo-fixture";
const fixture=import.meta.env.DEV&&new URLSearchParams(location.search).has("fixture")?createDemoHarness(new URLSearchParams(location.search).get("fixture")==="failure"):null;
createRoot(document.getElementById("root")!).render(<App initialData={fixture?.initialData} toolCaller={fixture?.toolCaller}/>);
