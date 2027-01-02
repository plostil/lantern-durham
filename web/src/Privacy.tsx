import { Page } from "./Page";

export const Privacy = () => (
  <Page title="Privacy">
    <p>Lantern Durham is an independent portfolio project. It is not a Durham Constabulary service, and it has no advertising or visitor tracking.</p>
    <h3>If you only look at the map</h3>
    <p>This site sets no cookies and keeps no record of your visit. It loads nothing from other sites. The figures are published police counts for 250 m squares, with no names or case details.</p>
    <p>If you press <b>Use my location</b>, your browser asks your permission first. Your position is used on your own device to choose a square. It is not sent to this site or kept.</p>
    <p>On <b>My area</b>, the area you choose is remembered in your browser, on your own device, so the page opens on it next time. It is not sent to this site. Choosing <b>Whole city</b> removes it, and so does clearing your browser's data for this site.</p>
    <h3>If you sign in</h3>
    <p>The site keeps your username, a scrambled form of your password that cannot be read back, your log entries, and a record of changes you make, with the time. Other people who sign in can see the username beside your entries. Use a made-up username that does not identify you. No email address or real name is asked for.</p>
    <p>One cookie keeps you signed in for up to 12 hours. It is needed for signing in and has no other use.</p>
    <p>To slow down password guessing, the site counts recent sign-in attempts by username and internet address. The count is scrambled, held in memory and never written to the database.</p>
    <h3>The companies that run it</h3>
    <p>Render runs the site and Neon holds its database. Both are set to Frankfurt, Germany. Like any web host, they may log internet addresses under their own privacy policies.</p>
    <h3>How long it is kept</h3>
    <p>Removing an entry hides it from the list. The entry and its history are still kept, and admins can read the history. Accounts, entries and the change record are kept for as long as the demonstration runs, then deleted with the database and any backup copies. To ask about your account or have it disabled, contact the person who gave it to you.</p>
  </Page>
);
