// Seed data adapted from the PMX agent test fixtures (mock partners, projects
// and tasks). Status columns keep Dataverse-style numeric choice values so the
// eval can check that internal constants never leak to users.
export const SCHEMA = `
CREATE TABLE gps_partner (
  gps_partnerid TEXT PRIMARY KEY,
  gps_name TEXT NOT NULL
);
CREATE TABLE gps_project (
  gps_projectid TEXT PRIMARY KEY,
  gps_name TEXT NOT NULL,
  gps_partner TEXT NOT NULL REFERENCES gps_partner(gps_partnerid),
  gps_objective TEXT,
  gps_projectstatus INTEGER
);
CREATE TABLE gps_task (
  gps_taskid TEXT PRIMARY KEY,
  gps_name TEXT NOT NULL,
  gps_project TEXT REFERENCES gps_project(gps_projectid),
  gps_startdate TEXT,
  gps_duedate TEXT,
  gps_progressstate INTEGER
);
`;

// gps_projectstatus / gps_progressstate: 921860000 Not Started, 921860001 In Progress, 921860002 Completed
export const SEED = {
  gps_partner: [
    { gps_partnerid: "aaaa-1111", gps_name: "Contoso Ltd" },
    { gps_partnerid: "cccc-3333", gps_name: "TechData Brazil" },
  ],
  gps_project: [
    { gps_projectid: "proj-0001", gps_name: "Contoso AI Enablement", gps_partner: "aaaa-1111", gps_objective: "Adopt AI across Contoso operations.", gps_projectstatus: 921860001 },
    { gps_projectid: "proj-0002", gps_name: "TechData Migration", gps_partner: "cccc-3333", gps_objective: "Move TechData workloads to Azure.", gps_projectstatus: 921860000 },
  ],
  gps_task: [
    { gps_taskid: "T-101", gps_name: "Kickoff workshop", gps_project: "proj-0001", gps_startdate: "2026-10-01", gps_duedate: "2026-10-15", gps_progressstate: 921860002 },
    { gps_taskid: "T-102", gps_name: "Copilot pilot plan", gps_project: "proj-0001", gps_startdate: "2026-10-20", gps_duedate: "2026-11-20", gps_progressstate: 921860001 },
    { gps_taskid: "T-103", gps_name: "Security review", gps_project: "proj-0001", gps_startdate: "2026-11-01", gps_duedate: "2026-12-20", gps_progressstate: 921860000 },
    { gps_taskid: "T-201", gps_name: "Landing zone design", gps_project: "proj-0002", gps_startdate: "2026-10-05", gps_duedate: "2026-11-10", gps_progressstate: 921860001 },
  ],
};
