# Presentation: Setting up CMWEB's own persistent Jenkins agent

**Length:** 15 minutes, 14 slides
**Focus:** the process for setting up a persistent EC2 Jenkins agent (the Jenkins team's guide), applied to CMWEB
**Sources:** `Slave_Migration.txt`, `Slave-Migration-Plan.md`, `cmweb-scripts/jobs_on_cloud/`

---

# Part A: The speech (no slides needed)

About 2,050 words, which is 14-15 minutes at a steady pace (about 140 words a minute). If you speak more slowly, shorten section 10 or 11. Section headings and timings are only there to help you keep your place; don't read them out. Text in *[square brackets]* is a cue for you, not something to say.

### 1. Opening  *(0:00-1:00)*

Good morning, everyone. Thank you for your time.

Today I'd like to talk about a change in how our Jenkins jobs will run. The Jenkins team is stopping the dedicated agents it provides for individual teams, and that includes the agents CMWEB uses today. From the 31st of January 2027, our current label, `CMWEB_SLAVE`, will be removed.

So before that date, we need to set up our own machine, an EC2 instance that we own and run, and connect it to Jenkins as what's called a persistent TEAM agent.

I'll spend most of the time on *how* that's done, step by step, following the Jenkins team's setup guide. Along the way I'll point out what's specific to CMWEB, because our jobs need a few extra things. At the end I'll go through our timeline and the open questions.

### 2. Why this matters to us  *(1:00-2:30)*

First, why this matters.

Almost every CMWEB Jenkins job runs on the `CMWEB_SLAVE_22` label. That includes all the indexing jobs that pull builds, commits and issues into CMWEB, the database migration job, the search index update, and our deployment jobs. All of them get that label from a single line in our job configuration, in `defaults.yaml`.

There's one exception: the post-build trigger job, which runs on a different label called `CMWEB_RECEPTION`. The Jenkins team has confirmed they will keep supporting that one for now, so it isn't part of this work. They've said they'd like us to take it over eventually, and we'll handle that when they ask.

Why should we care? Our jobs write directly to the production CMWEB database. If the label disappears and nothing replaces it, the jobs don't fail with an error. They just sit in the Jenkins queue, waiting for a machine that will never come. The CMWEB website would keep running, but its data would quietly go stale. So this is something we have to finish on time.

The good news is that the change to our job configuration is one line. The real work is building the machine and running it properly.

### 3. How a persistent agent works  *(2:30-4:00)*

Before the steps, let me briefly explain how a persistent agent works, because it makes the steps easier to follow.

On one side is the Jenkins server, which the Jenkins team runs: `ci-tools.ptc.sony.co.jp`. On the other side is our EC2 machine.

On our machine, a small Java program, the Jenkins agent, runs as a background service. It **connects out** to the Jenkins server. Jenkins doesn't log in to our machine; our machine calls Jenkins. To identify itself, it uses three values: the **host**, which is the Jenkins server address; the **node name**, which is our machine's name in Jenkins; and a **secret**, which works like a password for that node.

Once it's connected, Jenkins sends it any job whose label matches the label on our node. The jobs run as a user called `hudsonslave`, and the service is controlled with a command called `somc-agentctl`.

"Persistent" means the machine stays on all the time. It keeps its disk, its files and its mounts from one job to the next. That will matter later.

And the most important point is the split of responsibility. The Jenkins team's guide says clearly that they only *register* the machine in Jenkins. Everything else is ours: the operating system, the installed packages, disk space, security updates and any build failures. Once this is live, this machine belongs to CMWEB.

### 4. Before we start  *(4:00-5:00)*

Now the process itself. Before step zero, a few requirements.

The Jenkins team asks for Ubuntu 22.04 or later and at least 8 gigabytes of memory. Only DevEnv members or verified users and groups can do the setup.

For CMWEB we need a bit more. Every one of our jobs rebuilds the whole CMWEB application on the agent: it syncs the code, creates a Python environment and installs all our packages. Our jobs also skip the system package install step. So everything must already be on the machine.

That's why we won't start from a bare Ubuntu machine. We'll launch it from our own CMWEB agent image, which we build from the `cmweb-ansible` repository. That repository already has an Ubuntu 24 recipe. We'll check it has every package we need, and we'll give the machine more than the default 20 gigabytes of disk, because every job checks out code and builds an environment.

The machine also needs network access to our shared file storage (EFS), our database, OpenSearch and the cache, and it needs to go through the company proxy.

### 5. Step 0: Java 21  *(5:00-6:00)*

Step zero is installing Java 21.

The Jenkins server runs a recent version that needs Java 21 on the agent side. We install the `openjdk-21-jre` package using `sudo -E`, where `-E` keeps our proxy settings when we switch to root. Then we point the system's `default-java` link at the Java 21 folder, because that link is what the agent service uses. Finally we run `java --version` and check it says 21.

If an agent ever refuses to connect, the Java version is one of the first things to check.

For CMWEB we'll put Java 21 into the agent image itself. That way, if we ever rebuild the machine, it's already there and nobody has to remember this step.

### 6. Step 1: the jenkinsify script  *(6:00-7:00)*

Step one is running a script called `jenkinsify`.

We download it from our internal JFrog repository using a username and access token, make it executable, and run it with `sudo`. This script prepares the machine as a Jenkins agent. It sets up the `hudsonslave` user, installs the agent service and the `somc-agentctl` command, and creates a configuration template that we fill in later.

Two things to keep in mind. First, the token used for the download is a credential. It must never go into our code repositories or into the machine image.

Second, the guide has an important warning: if you run `jenkinsify` again later, it resets the SSH keys of the `hudsonslave` user to the defaults. So if anyone re-runs it, they need to put back any custom keys afterwards.

### 7. Step 2: requesting registration  *(7:00-8:30)*

Step two is asking the Jenkins team to register our machine. We raise a ticket in the DEVENVT project with the component set to "jenkins".

The ticket needs a few pieces of information.

The EC2 instance ID of our machine.

A node name. This is how the machine appears in Jenkins. We're proposing something like `cmweb-agent-noble-01`; "noble" is the Ubuntu 24 code name.

The team name, which is CMWEB, and an owner and contact people for the machine.

The number of executors, meaning how many jobs can run on the machine at once. The guide suggests three. We'll compare that with what our jobs use today, so we don't end up with jobs waiting in a queue.

And most importantly, the **label**. We're proposing a new label, `CMWEB_TEAM_24`, instead of reusing the old name. A new name means the old agents and the new one can run side by side, and we can move jobs over gradually and safely.

Once the request is approved, the Jenkins team emails three values to the contact person: the host, the node name and the secret. Since we can't control how long this takes, we plan to raise the ticket early in January.

### 8. Step 3: applying the configuration  *(8:30-9:30)*

Step three is putting those three values on the machine.

We copy the sample configuration file that `jenkinsify` created and name the copy "default". Then we open it and fill in the host, node and secret.

One small detail catches people out: in the sample file these lines start with a hash sign, which comments them out. You have to remove the hash, or the values are ignored and the agent won't connect.

There's also one CMWEB-specific addition here, and it's important. Some of our jobs rely on environment variables that come from the agent machine itself, not from our code. The main one is `AWS_ENV`, which tells our jobs which shared file storage to mount, for production or for stage. There are also a few `REPO` variables used by the indexing scripts. We'll copy their exact values from today's agents and set them on the new machine using a small systemd override file, which is the same method the guide uses for changing the service user. Without `AWS_ENV`, nothing is mounted and every indexing job fails.

### 9. Step 4: connecting  *(9:30-10:30)*

Step four is connecting.

We reload systemd so it picks up our override, then run `sudo somc-agentctl start`. To confirm, we run `somc-agentctl status` and look for "active, running". We also open the node's page in Jenkins in a browser and check that it shows as online.

Then comes the real test. We run one CMWEB job on the new label and watch it go through the important stages: syncing the code, mounting the shared storage, installing the application and running its command. If that works, the machine is ready.

So the whole process is: install Java, run jenkinsify, raise the ticket, fill in the configuration, start the agent.

### 10. Running it day to day  *(10:30-11:30)*

Now a word on running it after it's set up.

`somc-agentctl` covers the daily tasks: status, start and stop. The guide also explains how to run builds as a different user, and how to connect one machine to a second Jenkins server. We'll keep the default `hudsonslave` user.

On the second server: CMWEB uses two Jenkins servers, one for production and one for stage. Because the `AWS_ENV` value is set once per machine, we plan to use one agent per environment rather than one machine serving both. That keeps production and stage cleanly separated.

There's also one change we need in our own job scripts. Today every job mounts the shared storage at the start and never unmounts it. On a machine that stays on and runs three jobs at once, the second job will find the storage already mounted, and it may fail. So we'll add a simple check: if it's already mounted, reuse it. It's a small change, and it's safe on the old agents too, so we can make it before switching.

### 11. Troubleshooting  *(11:30-12:45)*

If something goes wrong, the guide gives a clear order to follow.

If the status shows the service failing or restarting, first stop and start the agent and check the status again.

If it still fails, check whether the machine can reach the Jenkins server at all, by downloading a small file called `agent.jar` from it. If that download fails, the problem is the network: usually the proxy or a security group.

If the download works, run the agent's launch command by hand. It prints the actual error message, which usually tells you exactly what's wrong.

From experience, the usual causes are: Java isn't set to version 21; a hash sign was left in the configuration file; or the job's label doesn't match the node's label. The last one is the easiest to miss, because the job doesn't fail. It just waits in the queue. So after every switch, we'll check the queue.

### 12. Our plan  *(12:45-13:45)*

Finally, our timeline.

In December we finish moving the CMWEB application itself to Ubuntu 24, which is already in progress.

In early January we build the agent image, launch a test machine and check it, and raise the DEVENVT ticket.

In mid-January we do the setup steps I've described, make the small fix to our storage mount step, move one job to the new label, and once that works, move all the jobs.

By the 24th of January, after a full day of scheduled jobs running cleanly, we tell the Jenkins team they can remove the old labels. That leaves a week of buffer before the 31st.

And if the Ubuntu 24 work runs late, we have a fallback: we can build an Ubuntu 22 agent the same way, so the deadline doesn't depend on the OS migration.

### 13. Open questions and close  *(13:45-14:30)*

There are a few open questions where we'd welcome help.

How many agents and executors does our current label have, so the new machine can match that capacity? What are the current values of `AWS_ENV` and the `REPO` variables on those machines? Does the stage Jenkins server lose its CMWEB label too, which would mean we need a stage agent as well? And will the Jenkins team keep publishing the base image that our agent image is built on?

That's everything from me. To sum up: one new machine, five setup steps, a one-line change to our jobs, and about a week of buffer before the deadline.

Thank you. I'm happy to take any questions.

---

# Part B: Slide version and reference

If you'd rather show slides, use the version below. Each slide has its content, plus short speaker notes under **Say:**. The **Backup** section at the end lists every command in one block, which is handy if someone asks for the exact commands.

| Part | Slides | Time |
| --- | --- | --- |
| Why we're doing this | 1-3 | 2.5 min |
| How a persistent agent works | 4 | 1.5 min |
| The setup process, step by step | 5-10 | 6.5 min |
| Running it day to day, and troubleshooting | 11-12 | 2.5 min |
| CMWEB plan and next steps | 13-14 | 1.5 min |
| Buffer for questions | | 0.5 min |

---

## Slide 1: Title  *(0:30)*

**Moving CMWEB to its own persistent Jenkins agent**
Replacing the `CMWEB_SLAVE_*` labels before 31 Jan 2027

*CMWEB team, December 2026*

**Say:** Today I'll walk through how we set up our own Jenkins agent on EC2, step by step, and what's specific to CMWEB.

---

## Slide 2: Why  *(1:00)*

- The Jenkins team is **stopping** dedicated team labels, to reduce their support work.
- **31 Jan 2027:** the `CMWEB_SLAVE_*` labels are removed.
- Each team must either:
  - delete jobs it no longer needs, **or**
  - run its **own EC2 instance** as a **TEAM agent** on `ci-tools` Jenkins.
- `CMWEB_RECEPTION_*` stays with the Jenkins team for now. They'd like us to take it over eventually.

**Say:** This isn't optional. If we do nothing, our jobs have no agent to run on after 31 January.

---

## Slide 3: What's affected  *(1:00)*

| Label | Used by | After 31 Jan |
| --- | --- | --- |
| `CMWEB_SLAVE_22` | **Almost every CMWEB job**: indexing, `migrate_db`, `update_search_index`, deploys | ❌ Removed, so we replace it |
| `CMWEB_RECEPTION_22` | `post_build_trigger_cmweb_index` only | ✅ Kept by the Jenkins team |

- The label is set in **one line**: `cmweb-scripts/jobs_on_cloud/defaults.yaml:8`.
- Our jobs write to the **production database**, so an agent outage means stale CMWEB data.

**Say:** The good news is that the code change is tiny. The work is building and running the machine.

---

## Slide 4: How a persistent agent works  *(1:30)*

```
   Our EC2 instance (Ubuntu 24)                       ci-tools Jenkins (controller)
 ┌──────────────────────────────┐                   ┌──────────────────────────────┐
 │ systemd: jenkins-agent@default│  outbound connect │ Node "cmweb-agent-noble-01"   │
 │   └─ java agent.jar           │ ────────────────▶ │ Label "CMWEB_TEAM_24"         │
 │      (HOST, NODE, SECRET)     │                   │ 3 executors                   │
 │ user: hudsonslave             │ ◀──── jobs ────── │ Jobs with node: CMWEB_TEAM_24 │
 └──────────────────────────────┘                   └──────────────────────────────┘
```

- **The agent connects out to Jenkins.** Jenkins doesn't need to SSH into our machine.
- **The connection identifies itself** with **HOST** (the controller), **NODE** (our node's name) and **SECRET** (the node's token).
- **It runs as a systemd service** (`jenkins-agent@default`) under the **`hudsonslave`** user, managed with **`somc-agentctl`**.
- **"Persistent"** means the agent is always on and keeps its disk and mounts between jobs. That matters for us later.
- **Responsibility split:** the Jenkins team only **registers** the node. Everything else (OS, packages, disk, build failures) is **ours**.

**Say:** The key point is the responsibility split. Once it's registered, this machine is ours to look after.

---

## Slide 5: Before we start  *(1:00)*

**The Jenkins team's requirements**
- Ubuntu **22.04 or later**. We use **24.04**.
- At least **8 GB** of memory.
- Only **DevEnv members or verified users/groups** can do the setup.

**CMWEB additions**
- Launch the instance from our **CMWEB agent AMI**, built with `cmweb-ansible` / `agent24.pkrvars.hcl`. It already has the build packages, `graphviz`, the EFS tools and so on.
- **Disk:** more than the 20 GB default. Every job runs `repo sync` and builds a virtualenv.
- **IAM profile** (`profile-cmweb-jenkins`) and **security groups** that can reach EFS, RDS, OpenSearch and memcached.
- **Network** access to the proxy (`proxy-sen.noc.sony.co.jp:10080`), Gerrit and JFrog.

**Say:** The guide gives the minimum. Our jobs rebuild the whole app on the agent, so the image has to have everything `make install` needs.

---

## Slide 6: Step 0: install Java 21  *(1:00)*

Jenkins controller **2.440 or later** needs **Java 21** on the agent.

```bash
sudo -E apt-get install openjdk-21-jre

cd /usr/lib/jvm/
sudo rm default-java
sudo ln -s java-21-openjdk-amd64 default-java

/usr/lib/jvm/default-java/bin/java --version   # expect: openjdk 21.x
```

- **`-E`** keeps our proxy environment variables when running under `sudo`.
- **The `default-java` link** is what the agent service uses, so it must point to Java 21.
- **CMWEB:** we'll **bake this into the AMI** (`noble.yml`), so a rebuilt machine already has it.

**Say:** If the agent can't connect, the Java version is the first thing to check.

---

## Slide 7: Step 1: run `jenkinsify`  *(1:00)*

```bash
curl -L -u "<username>:<TOKEN>" \
  https://ptcrepo.jfrog.io/artifactory/globaltools/misc/jenkinsify.sh -o /tmp/jenkinsify.sh
chmod a+x /tmp/jenkinsify.sh
sudo /tmp/jenkinsify.sh
```

- This prepares the machine as an agent:
  - the **`hudsonslave`** user;
  - the agent service and **`somc-agentctl`**;
  - the config template `/etc/jenkins-agent/instance.d/sample`.
- **Needs a JFrog username and token.** Never commit these or bake them into the AMI.
- ⚠️ **Running it again resets `hudsonslave`'s SSH keys** to the defaults. Re-apply any custom keys afterwards.

**Say:** This is a one-time manual step per machine. If someone re-runs it later, remember the SSH keys.

---

## Slide 8: Step 2: request registration (DEVENVT ticket)  *(1:30)*

Raise a **DEVENVT** ticket with component **`jenkins`**.

| Field | CMWEB value (proposed) |
| --- | --- |
| Summary | *Add Jenkins agent to ci-tools.ptc.sony.co.jp (CMWEB)* |
| EC2 instance id | `i-…` |
| Node name | `cmweb-agent-noble-01` (allowed: `0-9 a-z A-Z - _ .`) |
| Team | CMWEB |
| Owner / contacts | CMWEB owner + backup |
| Label(s) | **`CMWEB_TEAM_24`**: a new name, so old and new can run side by side |
| Executors | **3** (usual for private machines; match today's capacity) |
| Remote root | default `/home/hudsonslave/root` |

- After approval, the Jenkins team **emails HOST, NODE and SECRET** to the contact person.
- **Lead time:** raise the ticket early, in early January.

**Say:** The label is the field that matters most. It's what we put in `defaults.yaml`. We pick a new name so we can test before switching everything.

---

## Slide 9: Step 3: apply the configuration  *(1:00)*

```bash
sudo cp /etc/jenkins-agent/instance.d/sample /etc/jenkins-agent/instance.d/default
sudo vi /etc/jenkins-agent/instance.d/default
```

```bash
HOST="<Host from email>"
NODE="<Node from email>"
SECRET="<Secret from email>"
```

- **Remove the leading `#`** from each line. Commented lines are ignored, a common mistake.
- **The file name `default` is the instance name.** `somc-agentctl` uses it unless told otherwise.
- **SECRET is a credential.** Keep it on the machine only.

**CMWEB addition:** set the variables our jobs read **from the agent**, using a systemd override:

```ini
# /etc/systemd/system/jenkins-agent@.service.d/override.conf
[Service]
Environment=AWS_ENV=prod
Environment=REPO_MIRROR=<same as CMWEB_SLAVE_22>
Environment=REPO_MANIFEST=<…>
Environment=REPO_BRANCH=<…>
```

**Say:** Without `AWS_ENV`, no EFS is mounted and every indexing job fails. We copy the values from today's nodes.

---

## Slide 10: Step 4: connect  *(1:00)*

```bash
# only if a custom remote root was chosen in step 2
sudo mkdir -p <dir> && sudo chown -R hudsonslave:hudsonslave <dir>

sudo systemctl daemon-reload      # after any override.conf change
sudo somc-agentctl start
sudo somc-agentctl status         # expect: Active: active (running)
```

- **Check in the browser:** `https://ci-tools.ptc.sony.co.jp/computer/<NODE>/` should show the node **online**.
- **First test:** run one CMWEB job on the new label and check it gets through `repo sync`, the EFS mount and `make install`.

**Say:** That's the whole setup: Java, jenkinsify, ticket, config, start.

---

## Slide 11: Running it day to day  *(1:00)*

| Task | Command |
| --- | --- |
| Status | `sudo somc-agentctl status` |
| Stop / start | `sudo somc-agentctl stop` / `start` |
| Run as another user | systemd override `User=srvuser`, then `daemon-reload` (we **keep `hudsonslave`**) |
| Second controller (e.g. stage) | new file `instance.d/stage`, then `sudo INSTANCE=stage somc-agentctl start` |
| Retire the agent | DEVENVT ticket, component `jenkins` |

**CMWEB notes**
- **Prod and stage are different controllers:** `ci-tools.ptc.sony.co.jp` and `ci-tools.ptc-stage.sony.co.jp`. `AWS_ENV` is set per machine, so we plan **one agent per environment**, not one agent on two controllers.
- **The EFS mount persists on a long-running agent.** Our `cmweb-mount-efs` step must skip the mount if `/mnt/nfs` is already mounted.
- **Ours to look after:** OS patches, disk space, and rebuilding from the AMI.

**Say:** The EFS point is new for us. Before, a fresh mount per job was fine. On a persistent agent with 3 executors, the second job finds it already mounted.

---

## Slide 12: Troubleshooting  *(1:30)*

```
status shows "activating (auto-restart)" / FAILURE
          │
          ▼
1. Restart:   sudo somc-agentctl stop && sudo somc-agentctl start && sudo somc-agentctl status
          │ still failing
          ▼
2. Can we reach the controller?
   curl -SL -o test_agent.jar https://ci-tools.ptc.sony.co.jp/jnlpJars/agent.jar
   ls -l test_agent.jar      # missing → network or proxy problem
          │ file downloads fine
          ▼
3. Run the launcher by hand to see the real error:
   /usr/bin/somc-launch-jenkins-agent default
```

Common causes:

| Symptom | Likely cause |
| --- | --- |
| Agent won't start | `default-java` not Java 21; `#` left in the config file |
| Can't download `agent.jar` | Proxy or security group |
| Agent online but jobs wait in the queue | Job label doesn't match the node's label |
| Jobs fail at "mount efs" | `AWS_ENV` not set, or EFS already mounted |
| Jobs fail at `make install` | Package missing from the AMI (e.g. `somc-virtualenv3`, `python3-dev`) |

**Say:** A job whose label matches no online agent doesn't fail. It waits in the queue forever, so check the queue after switching.

---

## Slide 13: CMWEB rollout plan  *(1:00)*

| When | Step |
| --- | --- |
| Dec 2026 | Finish the Ubuntu 24 migration of the app |
| Early Jan | Build the AMI; launch and check a test instance; **raise the DEVENVT ticket** |
| Mid Jan | Steps 0-4; fix the EFS mount step; move **one job**, then all jobs (`defaults.yaml`) |
| By 24 Jan | One day of scheduled jobs OK, then tell the Jenkins team to remove `CMWEB_SLAVE_*` |
| 31 Jan | Old labels removed |

**Fallback:** if Ubuntu 24 is late, build an Ubuntu 22 agent the same way.

---

## Slide 14: Open questions and asks  *(0:30)*

- How many agents and executors does `CMWEB_SLAVE_22` have today? We'll match it.
- What are the current values of `AWS_ENV` and `REPO_*` on those nodes?
- Does **stage** Jenkins also lose `CMWEB_SLAVE_*`? Then we need a stage agent too.
- Will the Jenkins team keep publishing the `jenkins-slave-noble_base` AMI?
- Who owns OS patching for the agent?

**Questions?**

---

## Backup: the full command list (one machine)

```bash
# Step 0: Java 21
sudo -E apt-get install openjdk-21-jre
cd /usr/lib/jvm && sudo rm default-java && sudo ln -s java-21-openjdk-amd64 default-java
/usr/lib/jvm/default-java/bin/java --version

# Step 1: jenkinsify
curl -L -u "<username>:<TOKEN>" https://ptcrepo.jfrog.io/artifactory/globaltools/misc/jenkinsify.sh -o /tmp/jenkinsify.sh
chmod a+x /tmp/jenkinsify.sh && sudo /tmp/jenkinsify.sh

# Step 2: DEVENVT ticket (component: jenkins), then wait for the email

# Step 3: config + CMWEB environment
sudo cp /etc/jenkins-agent/instance.d/sample /etc/jenkins-agent/instance.d/default
sudo vi /etc/jenkins-agent/instance.d/default          # HOST / NODE / SECRET, no leading '#'
sudo mkdir -p /etc/systemd/system/jenkins-agent@.service.d
sudo vi /etc/systemd/system/jenkins-agent@.service.d/override.conf   # Environment=AWS_ENV=..., REPO_*
sudo systemctl daemon-reload

# Step 4: connect and check
sudo somc-agentctl start
sudo somc-agentctl status
# browser: https://ci-tools.ptc.sony.co.jp/computer/<NODE>/
```
