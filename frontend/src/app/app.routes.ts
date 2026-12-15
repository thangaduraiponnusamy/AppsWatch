import { Routes } from '@angular/router';
import { ShellComponent } from './shell.component';
import { adminGuard, authGuard, editGuard, featureGuard, manageGuard, projectGuard, superGuard, tenantGuard } from './core/auth.guard';
import { DashboardComponent } from './pages/dashboard.component';
import { ActivityComponent } from './pages/activity.component';
import { MonitorDetailComponent } from './pages/monitor-detail.component';
import { MonitorFormComponent } from './pages/monitor-form.component';
import { IncidentsComponent } from './pages/incidents.component';
import { MaintenanceComponent } from './pages/maintenance.component';
import { StatusPagesComponent } from './pages/status-pages.component';
import { SettingsComponent } from './pages/settings.component';
import { PublicStatusComponent } from './pages/public-status.component';
import { LoginComponent } from './pages/login.component';
import { SetPasswordComponent } from './pages/set-password.component';
import { GeneralSettingsComponent } from './pages/settings/general.component';
import { NotificationSettingsComponent } from './pages/settings/notifications.component';
import { ProjectSettingsComponent } from './pages/settings/projects.component';
import { UserSettingsComponent } from './pages/settings/users.component';
import { SecuritySettingsComponent } from './pages/settings/security.component';
import { AuditSettingsComponent } from './pages/settings/audit.component';
import { BackupSettingsComponent } from './pages/settings/backup.component';
import { AboutSettingsComponent } from './pages/settings/about.component';
import { TenantSettingsComponent } from './pages/settings/tenants.component';
import { LocationSettingsComponent } from './pages/settings/locations.component';
import { NoticeSettingsComponent } from './pages/settings/notices.component';
import { FeatureSettingsComponent } from './pages/settings/features.component';
import { VmsComponent } from './pages/vms.component';
import { UpdatesComponent } from './pages/updates.component';

export const routes: Routes = [
  { path: 'status/:slug', component: PublicStatusComponent },
  { path: 'login', component: LoginComponent, title: 'Sign in - AppsWatch' },
  { path: 'change-password', component: SetPasswordComponent, title: 'Change password - AppsWatch' },
  { path: 'reset-password', component: SetPasswordComponent, title: 'Reset password - AppsWatch' },
  {
    path: '',
    component: ShellComponent,
    canActivate: [authGuard],
    children: [
      { path: '', component: DashboardComponent, canActivate: [tenantGuard], title: 'Dashboard - AppsWatch' },
      { path: 'activity', component: ActivityComponent, canActivate: [tenantGuard], title: 'Alerts - AppsWatch' },
      { path: 'monitors/new', component: MonitorFormComponent, canActivate: [editGuard], title: 'New monitor - AppsWatch' },
      { path: 'monitors/:id', component: MonitorDetailComponent, canActivate: [tenantGuard], title: 'Monitor - AppsWatch' },
      { path: 'monitors/:id/edit', component: MonitorFormComponent, canActivate: [editGuard], title: 'Edit monitor - AppsWatch' },
      { path: 'incidents', component: IncidentsComponent, canActivate: [tenantGuard], title: 'Incidents - AppsWatch' },
      { path: 'updates', component: UpdatesComponent, canActivate: [tenantGuard], title: 'Updates - AppsWatch' },
      { path: 'maintenance', component: MaintenanceComponent, canActivate: [featureGuard('maintenance')], title: 'Maintenance - AppsWatch' },
      { path: 'notifications', redirectTo: 'settings/notifications' },
      { path: 'status-pages', component: StatusPagesComponent, canActivate: [featureGuard('status_pages')], title: 'Status pages - AppsWatch' },
      { path: 'automation', component: VmsComponent, canActivate: [manageGuard], data: { tab: 'machines' }, title: 'Servers - AppsWatch' },
      { path: 'automation/jobs', component: VmsComponent, canActivate: [featureGuard('automation')], data: { tab: 'jobs' }, title: 'Jobs - AppsWatch' },
      {
        path: 'settings',
        component: SettingsComponent,
        children: [
          { path: '', redirectTo: 'general', pathMatch: 'full' },
          { path: 'general', component: GeneralSettingsComponent, title: 'General settings - AppsWatch' },
          { path: 'notifications', component: NotificationSettingsComponent, canActivate: [manageGuard], title: 'Notifications - AppsWatch' },
          { path: 'teams', redirectTo: 'projects' },
          { path: 'projects', component: ProjectSettingsComponent, canActivate: [projectGuard], title: 'Projects - AppsWatch' },
          { path: 'users', component: UserSettingsComponent, canActivate: [adminGuard], title: 'Users - AppsWatch' },
          { path: 'features', component: FeatureSettingsComponent, canActivate: [adminGuard], title: 'Features - AppsWatch' },
          { path: 'locations', component: LocationSettingsComponent, canActivate: [adminGuard], title: 'Private locations - AppsWatch' },
          { path: 'tenants', component: TenantSettingsComponent, canActivate: [superGuard], title: 'Tenants - AppsWatch' },
          { path: 'notices', component: NoticeSettingsComponent, canActivate: [superGuard], title: 'Platform notices - AppsWatch' },
          { path: 'security', component: SecuritySettingsComponent, title: 'Security - AppsWatch' },
          { path: 'sign-in', redirectTo: 'security' },
          { path: 'audit', component: AuditSettingsComponent, canActivate: [manageGuard], title: 'Audit log - AppsWatch' },
          { path: 'backup', component: BackupSettingsComponent, canActivate: [manageGuard], title: 'Backup - AppsWatch' },
          { path: 'about', component: AboutSettingsComponent, title: 'About - AppsWatch' },
        ],
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
