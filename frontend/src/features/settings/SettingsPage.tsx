import {LayoutRegion} from "../appearance/LayoutRegion";
import { Boxes, Database, Factory, KeyRound, MapIcon, PackagePlus, RefreshCw, ScrollText } from "lucide-react";
import { Fragment, useEffect, useState, useRef, type ReactElement, type ReactNode } from "react";

import { isAdminRole, isHostRole } from "../../lib/roles";
import type { EqmCharacter } from "../../types/characters";
import type { PermissionMatrix, RoleDefinition, SectionSettings, SdeImportProgress, SdeStatus } from "../../types/settings";
import { DatabaseAdministration } from "./DatabaseAdministration";
import { EQMBotAdmin } from "./EQMBotAdmin";
import { AppUpdatePanel, type useAppUpdate } from "./AppUpdate";
import "./sdeMaintenance.css";

type ApiClient = <T>(path: string, options?: RequestInit) => Promise<T>;
type UserAccount = { id: number; email: string; display_name: string; role: string; timezone?: string; created_at?: string };
type MetricComponent = (props: { icon: ReactNode; label: string; value: number | string; delta?: string }) => ReactElement;
type ManagedFormComponent = (props: { children: ReactNode; onSubmit: (form: FormData) => Promise<void>; submitLabel?: string }) => ReactElement;

type SettingsPageProps = {
  currentUser: UserAccount;
  api: ApiClient;
  Metric: MetricComponent;
  ManagedForm: ManagedFormComponent;
  accountLabel: (user: UserAccount) => string;
  appUpdate: ReturnType<typeof useAppUpdate>;
};

function sdeSize(bytes:number) {
  return bytes < 1048576 ? `${(bytes/1024).toFixed(1)} KiB` : `${(bytes/1048576).toFixed(1)} MiB`;
}

export function SettingsPage({ currentUser, api, Metric, ManagedForm, accountLabel, appUpdate }: SettingsPageProps) {
  const adminAccess = isAdminRole(currentUser.role);
  const hostAccess = isHostRole(currentUser.role);
  const [characters, setCharacters] = useState<EqmCharacter[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [suppressPeekNotifications, setSuppressPeekNotifications] = useState(false);
  const [sdeStatus, setSdeStatus] = useState<SdeStatus | null>(null);
  const [sdePath, setSdePath] = useState("/sde");
  const lastCompletedSdeJob = useRef<string | null>(null);
  const [sdeImportAfterDownload, setSdeImportAfterDownload] = useState(false);
  const [sdeSource, setSdeSource] = useState<"yaml" | "ccp_http">("yaml");
  const [sdeBusy, setSdeBusy] = useState(false);
  const [sdeImportState, setSdeImportState] = useState<SdeImportProgress | null>(null);

  async function loadCharacters() {
    setCharacters(await api<EqmCharacter[]>("/characters"));
  }

  async function loadSdeStatus() {
    if (!adminAccess) return;

    const status = await api<SdeStatus>("/sde/status");
    setSdeStatus(status);
    setSdePath((current) => current === "/sde" ? status.default_source_path || "/sde" : current);
  }

  async function loadSdeImportState() {
    if (!adminAccess) return;

    const state = await api<SdeImportProgress>("/sde/import-status");
    setSdeImportState(state);
    setSdeBusy(Boolean(state.running));
    if (state.status === "success" && state.completed_at && (state.id || state.completed_at) !== lastCompletedSdeJob.current) {
      lastCompletedSdeJob.current = state.id || state.completed_at;
      await loadSdeStatus();
      if (state.action === "download" && state.source_path) setSdePath(state.source_path);
      setMessage(state.action === "download" && !state.import_after_download ? "SDE archive downloaded and validated. It is ready to import." : "SDE import complete. Static data counts refreshed.");
    }
  }

  async function patchNotificationSuppression(value: boolean) {
    setSettingsError(null);
    try {
      const settings = await api<{ suppress_peek_notifications: boolean }>("/notifications/settings", { method: "PATCH", body: JSON.stringify({ suppress_peek_notifications: value }) });
      setSuppressPeekNotifications(settings.suppress_peek_notifications);
      setMessage("Notification suppression updated.");
    } catch (err) {
      setSettingsError(err instanceof Error ? err.message : "Settings update failed");
    }
  }

  async function patchCharacter(character: EqmCharacter, body: Record<string, unknown>, success: string) {
    setSettingsError(null);
    try {
      const updated = await api<EqmCharacter>(`/characters/${character.id}`, { method: "PATCH", body: JSON.stringify(body) });
      setCharacters((current) => current.map((item) => item.id === updated.id ? updated : item));
      setMessage(success);
    } catch (err) {
      setSettingsError(err instanceof Error ? err.message : "Settings update failed");
    }
  }

  async function changeWalletOptOut(character: EqmCharacter, optedOut: boolean) {
    if (optedOut && !window.confirm(`Stop collecting ${character.name}'s wallet history? This permanently deletes every stored balance snapshot and wallet journal event for this character.`)) return;
    await patchCharacter(character, { wallet_history_opt_out: optedOut }, optedOut ? `${character.name} wallet history deleted and future collection disabled.` : `${character.name} wallet history collection enabled.`);
  }

  async function changeWalletCorporationOptIn(character: EqmCharacter, optedIn: boolean) {
    await patchCharacter(character, { wallet_corporation_analytics_opt_in: optedIn }, optedIn ? `${character.name} explicitly opted into corporation Financial Analytics.` : `${character.name} was removed from corporation Financial Analytics.`);
  }

  async function downloadSde() {
    setSdeBusy(true);setSettingsError(null);setMessage(null);
    try {
      const state=await api<SdeImportProgress>(sdeSource === "ccp_http" ? "/sde/http-import" : "/sde/download",{method:"POST",body:JSON.stringify(sdeSource === "ccp_http" ? {} : {import_after_download:sdeImportAfterDownload})});
      setSdeImportState(state);setMessage(sdeSource === "ccp_http" ? "Full HTTP SDE import queued. Progress stays available if you leave this page." : "SDE download queued. Progress stays available if you leave this page.");
    } catch(err) {
      setSettingsError(err instanceof Error?err.message:"Unable to queue download");
      await loadSdeImportState().catch(()=>setSdeBusy(false));
    }
  }

  async function importSde(agentsOnly = false) {
    setSdeBusy(true);
    setSettingsError(null);
    setMessage("Starting SDE import. Progress will update here while EQM keeps working...");
    try {
      const state = await api<SdeImportProgress>("/sde/import", { method: "POST", body: JSON.stringify({ source_path: sdePath, ...(agentsOnly ? {sections:["agents"]} : {}) }) });
      setSdeImportState(state);
      setSdeBusy(Boolean(state.running));
      setMessage("SDE import queued for the worker. Progress stays available if you leave this page.");
    } catch (err) {
      setMessage(null);
      setSettingsError(err instanceof Error ? err.message : "SDE import failed");
      await loadSdeImportState().catch(()=>setSdeBusy(false));
    }
  }

  useEffect(() => {
    void loadCharacters().catch((err) => setSettingsError(err instanceof Error ? err.message : "Unable to load settings"));
    void loadSdeStatus().catch((err) => adminAccess && setSettingsError(err instanceof Error ? err.message : "Unable to load SDE status"));
    void loadSdeImportState().catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!adminAccess) return;
    const timer = window.setInterval(() => { void loadSdeImportState().catch(() => undefined); }, sdeBusy ? 3000 : 15000);
    return () => window.clearInterval(timer);
  }, [adminAccess, sdeBusy]);

  const manageable = characters.filter((character) => character.can_manage || adminAccess);
  const sdeProgressStats = sdeImportState?.stats;
  const sdeProgressLabel = sdeImportState?.running
    ? `${sdeImportState.stage ?? "working"}${sdeProgressStats?.type_dogma_attributes ? ` · ${sdeProgressStats.type_dogma_attributes.toLocaleString()} type dogma attrs` : ""}${sdeProgressStats?.type_dogma_effects ? ` · ${sdeProgressStats.type_dogma_effects.toLocaleString()} type effects` : ""}${sdeProgressStats?.blueprint_activities ? ` · ${sdeProgressStats.blueprint_activities.toLocaleString()} recipes` : ""}`
    : sdeImportState?.status === "success"
      ? `Last ${sdeImportState.action === "download" && !sdeImportState.import_after_download ? "download" : "import"} complete${sdeImportState.completed_at ? ` at ${new Date(sdeImportState.completed_at).toLocaleString()}` : ""}`
      : sdeImportState?.status === "failed"
        ? sdeImportState.error ?? "Last import failed"
        : "No SDE maintenance running";

  return (
    <LayoutRegion region="settings" className="stacked">
      {adminAccess && <div key="settings-eqmbot" data-layout-id="settings-eqmbot" data-layout-label="EQMBot"><EQMBotAdmin api={api}/></div>}
      <section key="settings-1" data-layout-id="settings-1" data-layout-label="Character Privacy" className="panel stacked">
        <h3>Character Privacy</h3>
        {message && <div className="notice inline">{message}</div>}
        {settingsError && <div className="mini-alert">{settingsError}</div>}
        {adminAccess && (
          <div className="privacy-placard">
            <label className="check"><input type="checkbox" checked={suppressPeekNotifications} onChange={(event) => void patchNotificationSuppression(event.target.checked)} /> Suppress sync peek notifications for development or mandatory-public ESI corporations</label>
          </div>
        )}
        <div className="privacy-placard"><strong>Wallet privacy:</strong> By default, wallet sync is visible only to its owner and excluded from corporation calculations. A pilot may explicitly opt into corporation Financial Analytics; small participation pools can make an aggregate easier to infer. Hard opt-out permanently deletes stored history and stops collection. Staff cannot enable either choice for a pilot.</div>
        <div className="card-list">
          {manageable.map((character) => (
            <article key={character.id}>
              <strong>{character.name}</strong>
              <span>{character.corporation_name ?? "Unknown corporation"}{character.owner_display_name ? ` · ${character.owner_display_name}` : ""}</span>
              <label className="check"><input type="checkbox" checked={Boolean(character.public_assets_visible)} onChange={(event) => void patchCharacter(character, { public_assets_visible: event.target.checked }, `${character.name} public asset visibility updated.`)} /> Public assets visible to members</label>
              <label className="check"><input type="checkbox" checked={Boolean(character.sync_opt_out)} onChange={(event) => void patchCharacter(character, { sync_opt_out: event.target.checked }, `${character.name} sync preference updated.`)} /> Keep this character private from shared Quartermaster sync</label>
              {character.owner_user_id === currentUser.id && <label className="check"><input type="checkbox" checked={Boolean(character.wallet_corporation_analytics_opt_in)} disabled={character.wallet_history_opt_out} onChange={(event) => void changeWalletCorporationOptIn(character, event.target.checked)} /> Include my wallet in corporation Financial Analytics</label>}
              {character.owner_user_id === currentUser.id && <label className="check"><input type="checkbox" checked={Boolean(character.wallet_history_opt_out)} onChange={(event) => void changeWalletOptOut(character, event.target.checked)} /> Hard opt out of wallet history collection and display</label>}
              {character.wallet_corporation_analytics_opt_in && !character.wallet_history_opt_out && <div className="privacy-placard">The owner explicitly opted this character into corporation financial aggregates. Individual wallet pages remain owner-only, but small participation pools can make aggregate values easier to infer.</div>}
              {character.wallet_history_opt_out && <div className="privacy-placard">Wallet collection is disabled. Stored wallet history has been deleted and staff cannot override this setting.</div>}
              {character.sync_opt_out && <div className="privacy-placard">This character does not wish to be synced. Admins can override a data sync for administrative review, but private ISK values remain hidden from every other account.</div>}
            </article>
          ))}
          {manageable.length === 0 && <p className="empty">No manageable characters found.</p>}
        </div>
      </section>
      {adminAccess && (
        <div className="stacked" data-layout-label="Maintenance">
        {hostAccess && <AppUpdatePanel update={appUpdate} />}
        <section className="panel stacked sde-maintenance-panel">
          <div className="section-heading">
            <div><h3>SDE Maintenance</h3><p>Download CCP’s latest static data and import it through the background worker.</p></div>
            <button type="button" onClick={() => { void loadSdeStatus(); void loadSdeImportState(); }}>Refresh</button>
          </div>
          <div className="sde-maintenance-actions stacked">
            <h4>Get the latest SDE</h4>
            <label>SDE source<select value={sdeSource} disabled={sdeBusy} onChange={event=>setSdeSource(event.target.value as "yaml" | "ccp_http")}><option value="yaml">YAML ZIP (default / fallback)</option><option value="ccp_http">CCP SDE API (JSONL)</option></select></label>
            <p className="muted">{sdeSource === "ccp_http" ? "Fetch and validate the tables EQM uses from one pinned CCP release, then run a full background import." : "Download and validate CCP’s YAML archive. Downloading alone leaves the imported data as it is."}</p>
            {sdeSource === "yaml" && <label className="check"><input type="checkbox" checked={sdeImportAfterDownload} disabled={sdeBusy} onChange={event=>setSdeImportAfterDownload(event.target.checked)}/>Import automatically after a successful download</label>}
            <button type="button" disabled={sdeBusy} onClick={()=>void downloadSde()}>{sdeBusy?"SDE maintenance in progress":sdeSource === "ccp_http" ? "Fetch and import full HTTP SDE" : "Download latest SDE"}</button>
            <p className="muted" role="status">{sdeProgressLabel}{sdeImportState?.status === "queued" ? " — waiting for the worker" : ""}</p>
            {sdeImportState?.source && <p className="muted">Job source: {sdeImportState.source === "ccp_http" ? "CCP SDE API (JSONL)" : "YAML ZIP / mounted directory"}</p>}
            {sdeImportState?.action === "download" && <p className="muted">Downloaded {sdeSize(sdeImportState.bytes_received??0)}{sdeImportState.total_bytes?` of ${sdeSize(sdeImportState.total_bytes)}`:""}</p>}
            {sdeImportState?.action === "http_import" && <div className="notice inline" style={{overflowWrap:"anywhere"}}><strong>HTTP release: {sdeImportState.download?.release ?? "Awaiting manifest"}</strong><p>Build: {sdeImportState.download?.build ?? "—"} · Tables validated: {sdeImportState.tables_completed ?? 0} / {sdeImportState.tables_total ?? "—"} · {sdeSize(sdeImportState.bytes_received ?? 0)} decoded</p>{Boolean(sdeImportState.download?.missing_optional_tables?.length) && <p>Optional tables absent: {sdeImportState.download?.missing_optional_tables?.join(", ")}. Existing optional-data behavior is preserved.</p>}</div>}
            {sdeImportState?.download?.build && sdeImportState.action === "download" && <div className="notice inline"><strong>SDE build {sdeImportState.download.build}</strong><p>{sdeImportState.download.path?.split(/[\\/]/).pop()}</p><p>Archive SHA-256: <code style={{overflowWrap:"anywhere"}}>{sdeImportState.download.sha256}</code></p>
              {sdeImportState.source_path && <button type="button" disabled={sdeBusy} onClick={()=>setSdePath(sdeImportState.source_path!)}>Use downloaded archive for import</button>}</div>}
            <p className="muted" style={{overflowWrap:"anywhere"}}>Last successful HTTP import: {sdeImportState?.last_successful_http_import ? `${sdeImportState.last_successful_http_import.release} · build ${sdeImportState.last_successful_http_import.build}` : "None recorded"}</p>
            {sdeImportState?.failure_stage && <p className="mini-alert">Failed during: {sdeImportState.failure_stage}</p>}
            {sdeImportState?.status === "failed" && <p className="mini-alert" role="alert">{sdeImportState.error}</p>}
            {sdeSource === "ccp_http" && <p className="muted">Imports commit in stages. If an import fails, retry a full HTTP import; the failed release is never marked successfully imported. Switch back to YAML ZIP to use a mounted archive or directory.</p>}
          </div>
          <p className="muted">Stored totals show all current rows. This import shows rows processed in the current or last run; zero may mean that dataset was not selected. Indented rows show related detail counts.</p>
          <div className="table-scroll"><table className="sde-counts-table"><thead><tr><th>Imported dataset</th><th>Stored total</th><th>{sdeBusy ? "This import (so far)" : "Last import"}</th></tr></thead><tbody>
            {SDE_COUNT_GROUPS.map(group => <Fragment key={group.label}><tr><th colSpan={3}>{group.label}</th></tr>{group.rows.map(([key,label,nested]) => <tr key={key}><td>{nested ? "↳ " : ""}{label}</td><td>{typeof sdeStatus?.[key] === "number" ? Number(sdeStatus[key]).toLocaleString() : "—"}</td><td>{typeof sdeProgressStats?.[key] === "number" ? Number(sdeProgressStats[key]).toLocaleString() : "—"}</td></tr>)}</Fragment>)}
          </tbody></table></div>
          {sdeSource === "yaml" && <><label>SDE path<input value={sdePath} onChange={(event) => setSdePath(event.target.value)} placeholder="/sde or /sde/sde.zip" /></label>
          <button type="button" disabled={sdeBusy} onClick={() => void importSde()}><RefreshCw size={18} /> {sdeBusy ? "Maintenance in progress" : "Queue SDE import"}</button>
          <button type="button" disabled={sdeBusy} onClick={() => void importSde(true)}>Queue agents-only import</button></>}
        </section>
        </div>
      )}
      {hostAccess && <DatabaseAdministration api={api} />}
      {adminAccess && <SectionModuleSettings api={api} />}
      {adminAccess && <PermissionsAdmin api={api} ManagedForm={ManagedForm} accountLabel={accountLabel} />}
    </LayoutRegion>
  );
}

function SectionModuleSettings({ api }: { api: ApiClient }) {
  const [settings, setSettings] = useState<SectionSettings | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadSettings() {
    setSettings(await api<SectionSettings>("/auth/sections/enabled"));
  }

  async function toggleSection(sectionKey: string) {
    if (!settings) return;

    const disabled = new Set(settings.disabled_sections);
    if (disabled.has(sectionKey)) disabled.delete(sectionKey);
    else disabled.add(sectionKey);

    setError(null);
    try {
      const updated = await api<SectionSettings>("/auth/sections/enabled", { method: "PATCH", body: JSON.stringify({ disabled_sections: Array.from(disabled) }) });
      setSettings(updated);
      const label = settings.sections.find((section) => section.key === sectionKey)?.label ?? sectionKey;
      setMessage(`${label} ${disabled.has(sectionKey) ? "disabled" : "enabled"}. Refresh signed-in sessions to apply navigation changes.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update section switches.");
    }
  }

  useEffect(() => {
    void loadSettings().catch((err) => setError(err instanceof Error ? err.message : "Unable to load section switches."));
  }, []);

  const protectedSections = new Set(["overview", "settings", "profile"]);

  return (
    <section className="panel stacked">
      <div className="section-heading">
        <div><h3>Section Switches</h3><p>Globally enable or disable major EQM modules without changing role permission rules.</p></div>
        <button type="button" onClick={() => void loadSettings()}>Refresh</button>
      </div>
      {message && <div className="notice inline">{message}</div>}
      {error && <div className="mini-alert">{error}</div>}
      <div className="section-toggle-grid">
        {settings?.sections.map((section) => {
          const disabled = settings.disabled_sections.includes(section.key);
          const locked = protectedSections.has(section.key);
          return <label key={section.key} className={`section-toggle-card ${disabled ? "disabled" : "enabled"}`}><input type="checkbox" checked={!disabled} disabled={locked} onChange={() => void toggleSection(section.key)} /><strong>{section.label}</strong><span>{locked ? "Always available" : disabled ? "Hidden globally" : "Enabled"}</span></label>;
        })}
        {!settings && <p className="empty">Loading section switches...</p>}
      </div>
    </section>
  );
}

function PermissionsAdmin({ api, ManagedForm, accountLabel }: { api: ApiClient; ManagedForm: ManagedFormComponent; accountLabel: (user: UserAccount) => string }) {
  const [matrix, setMatrix] = useState<PermissionMatrix | null>(null);
  const [users, setUsers] = useState<UserAccount[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const roles = matrix?.roles.filter((role) => !["host", "admin"].includes(role)) ?? [];

  async function loadPermissions() {
    const [permissionPayload, userRows] = await Promise.all([
      api<PermissionMatrix>("/auth/permissions"),
      api<UserAccount[]>("/auth/users"),
    ]);
    setMatrix(permissionPayload);
    setUsers(userRows);
  }

  function roleValue(role: string, section: string) {
    return matrix?.role_permissions.find((row) => row.role === role && row.section === section)?.can_view;
  }

  function userValue(userId: number, section: string) {
    return matrix?.user_permissions.find((row) => row.user_id === userId && row.section === section)?.can_view;
  }

  async function createRole(form: FormData) {
    setError(null);
    try {
      const role = await api<RoleDefinition>("/auth/roles", { method: "POST", body: JSON.stringify({ display_name: form.get("display_name"), name: form.get("name"), base_role: form.get("base_role") }) });
      setMessage(`${role.display_name} role created.`);
      await loadPermissions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create role");
    }
  }

  async function patchRole(role: string, section: string, value: string) {
    setError(null);
    await api(`/auth/permissions/roles/${role}`, { method: "PATCH", body: JSON.stringify({ section, can_view: value === "default" ? null : value === "allow" }) });
    setMessage(`${role} ${section} permission updated.`);
    await loadPermissions();
  }

  async function patchUser(userId: number, section: string, value: string) {
    setError(null);
    await api(`/auth/permissions/users/${userId}`, { method: "PATCH", body: JSON.stringify({ section, can_view: value === "inherit" ? null : value === "allow" }) });
    setMessage("User permission updated.");
    await loadPermissions();
  }

  useEffect(() => {
    void loadPermissions().catch((err) => setError(err instanceof Error ? err.message : "Unable to load permissions"));
  }, []);

  return (
    <section className="panel stacked">
      <div className="section-heading">
        <div><h3>Section Permissions</h3><p>Choose what roles can see, then add individual account exceptions where needed.</p></div>
        <button type="button" onClick={() => void loadPermissions()}>Refresh</button>
      </div>
      {message && <div className="notice inline">{message}</div>}
      {error && <div className="mini-alert">{error}</div>}
      <h4>Create role</h4>
      <ManagedForm submitLabel="Create role" onSubmit={createRole}>
        <label>Display name<input name="display_name" placeholder="Logistics" required /></label>
        <label>Machine name<input name="name" placeholder="logistics" /></label>
        <label>Base role<select name="base_role" defaultValue="member"><option value="view_only">View Only</option><option value="member">Member</option><option value="officer">Officer</option><option value="intel_analyst">Intel Analyst</option><option value="quartermaster">Quartermaster</option><option value="director">Director</option></select></label>
      </ManagedForm>
      <h4>Role defaults</h4>
      <div className="permission-grid">
        <div className="permission-header">Section</div>
        {roles.map((role) => <div key={role} className="permission-header">{role}</div>)}
        {matrix?.sections.map((section) => (
          <Fragment key={section.key}>
            <div><strong>{section.label}</strong><span>Default: {section.default_roles.join(", ")}</span></div>
            {roles.map((role) => {
              const value = roleValue(role, section.key);
              return <label key={`${role}-${section.key}`}><select value={value === undefined ? "default" : value ? "allow" : "deny"} onChange={(event) => void patchRole(role, section.key, event.target.value)}><option value="default">Default</option><option value="allow">Allow</option><option value="deny">Deny</option></select></label>;
            })}
          </Fragment>
        ))}
      </div>
      <h4>User overrides</h4>
      <div className="card-list permission-user-list">
        {users.filter((user) => !["host", "admin"].includes(user.role)).map((user) => (
          <article key={user.id}>
            <strong>{accountLabel(user)} <span className="muted">({user.role})</span></strong>
            <div className="permission-user-grid">
              {matrix?.sections.map((section) => {
                const value = userValue(user.id, section.key);
                return <label key={`${user.id}-${section.key}`}>{section.label}<select value={value === undefined ? "inherit" : value ? "allow" : "deny"} onChange={(event) => void patchUser(user.id, section.key, event.target.value)}><option value="inherit">Inherit</option><option value="allow">Allow</option><option value="deny">Deny</option></select></label>;
              })}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

const SDE_COUNT_GROUPS: {label:string;rows:[string,string,boolean?][]}[] = [
  {label:"Inventory",rows:[["categories","Categories"],["groups","Groups",true],["types","Types",true]]},
  {label:"Universe",rows:[["regions","Regions"],["constellations","Constellations",true],["systems","Solar systems",true],["stargates","Stargates",true],["stations","Stations",true],["celestials","Celestials"],["celestial_planets","Planets",true],["celestial_moons","Moons",true],["celestial_belts","Asteroid belts",true],["celestial_stars","Stars",true],["agents","NPC agents"]]},
  {label:"Dogma",rows:[["dogma_attributes","Attribute definitions"],["dogma_effects","Effect definitions"],["dogma_modifiers","Effect modifiers",true],["type_dogma_attributes","Type attribute values"],["type_dogma_effects","Type effect mappings"],["type_dogma_default_effects","Default effect mappings",true]]},
  {label:"Blueprints",rows:[["blueprint_activities","Activities / recipes"],["blueprint_products","Product rows",true],["activity_inputs","Material input rows",true],["skipped_activities","Unsupported activities skipped"]]},
  {label:"Planetary industry",rows:[["planet_schematics","Schematics"],["planet_schematic_inputs","Input rows",true],["planet_schematic_outputs","Output rows",true]]},
];
