package im.platform.client.ui
import android.app.Application
import im.platform.client.group.*
import im.platform.client.ui.i18n.errorKey
import androidx.lifecycle.AndroidViewModel
import im.platform.client.send.*
import im.platform.client.send.Wire as SendWire
import im.platform.client.storage.Repository
import im.platform.client.sync.*
import im.platform.client.plugin.*
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
data class ConversationPreview(val text:String,val time:Long)
internal data class ChatPanel(
    val group: String = "", val status: String = "offline", val revision: Long? = null,
    val selection: Selection? = null, val explicitDefault: Boolean = false,
    val content: CheckedContent? = null, val guest: GuestLease? = null
)

internal data class PollPanel(
    val view: PollView? = null, val guest: GuestLease? = null,
    val loaded: Boolean = false, val failure: String? = null, val awaitingVote: Boolean = false
)

// The reader checks this flag off the main thread for every resource. All
// mutation and view cleanup happens on the main thread, before a new mount.
internal class GuestLease(val script: CheckedContent.Script) {
    @Volatile var active = true
        private set
    var release: (() -> Unit)? = null
    fun revoke() {
        active = false
        val close = release
        release = null
        close?.invoke()
    }
}
data class WorkspaceState(val groupSuccessRevision:Long=0,val groupPending:GroupOperation?=null,val groups:List<MemberRow> = emptyList(),val groupBusy:Boolean=false,val groupStatus:String="",val groupError:String="",val language:String="en",val languageStored:Boolean=true,val appearance:Appearance=Appearance(),val busy:Boolean=false,val error:String?=null,val session:SendSession?=null,val offlineAccount:String?=null,val profile:User?=null,val friendsStatus:String="loading",val friends:List<Friend> = emptyList(),val results:List<User> = emptyList(),val searchComplete:Boolean=false,val conversations:List<String> = emptyList(),val selected:String="",val messages:List<List<String?>> = emptyList(),val connection:String="offline",val sync:String="idle",val unavailable:List<String> = emptyList(),val endpoint:String="https://localhost:8443",val previews:Map<String,ConversationPreview> = emptyMap(),val registered:Boolean=false)
class WorkspaceViewModel(application:Application):AndroidViewModel(application) {
    private val scope=CoroutineScope(SupervisorJob()+Dispatchers.Main.immediate)
    private val preferences=Preferences(application)
    private var friendRevision=0L;private var friendCursor="";private var repository:Repository?=null;private var listRevision=0L;private val activity=mutableMapOf<String,Long>()
    private var auth:Auth?=null;private var sync:SyncViewModel?=null;private var offlineRepository:Repository?=null;private var generation=0L;private var operation=0L;private var observers:Job?=null;private var refreshTimer:Job?=null
    private val mutable=MutableStateFlow(WorkspaceState());val state:StateFlow<WorkspaceState> = mutable.asStateFlow()
    private fun publish(change:(WorkspaceState)->WorkspaceState){
        mutable.value=change(mutable.value)
        reconcileChat()
    }
    private val surfaces = mutableMapOf<String, GroupSurface>()
    private var visible = ""
    private var host: GroupSurface? = null
    private var verification: Job? = null
    private var deadline: Job? = null
    private var lookup: Job? = null
    private var pollCheck: Job? = null
    private var pollDeadline: Job? = null
    private var polls: Polls? = null
    private val pendingVotes = mutableMapOf<String, Ballot>()
    private val currentPoll = MutableStateFlow<PollPanel?>(null)
    internal val poll = currentPoll.asStateFlow()
    private val currentPanel = MutableStateFlow(ChatPanel())
    private val currentDetail = MutableStateFlow<Detail?>(null)
    internal val panel = currentPanel.asStateFlow()
    internal val detail = currentDetail.asStateFlow()

    internal fun showChat(id: String, session: SendSession?) {
        if (id != state.value.selected || session !== state.value.session) return
        visible = id
        reconcileChat()
    }

    internal fun hideChat() {
        visible = ""
        retireDetail()
        stopPanel()
    }

    private fun retireChat() {
        hideChat()
        surfaces.values.forEach { it.retire() }
        surfaces.clear()
        pendingVotes.clear()
    }

    private val socketChange = Mutex()
    private fun online(s: WorkspaceState) = !socketChange.isLocked && visible.isNotEmpty() && s.selected == visible &&
        s.session != null && s.session === auth?.session && s.connection == "ready" &&
        sync?.send?.state?.value?.connection == "ready" && s.sync != "failed" && visible !in s.unavailable

    private fun reconcileChat() {
        if (visible.isEmpty()) return
        val s = state.value
        val live = online(s)
        val message = detail.value?.message
        if (message != null && (!live || !isVisible(message))) retireDetail()
        val group = live && s.groups.any { it.conversationId == visible && it.user.userId == s.session!!.userId }
        if (!group) {
            if (polls != null) stopPoll("group unavailable")
            if (host != null) stopPanel()
            return
        }
        if (polls != null) return
        val target = surfaces.getOrPut(visible) {
            newSurface(visible, checkNotNull(s.session), checkNotNull(auth))
        }
        if (target !== host) startPanel(target)
    }

    private fun newSurface(group: String, session: SendSession, owner: Auth) =
        GroupSurface(session.userId, group) { actor, path ->
            check(actor == session.userId)
            owner.chatRead(session, path)
        }

    private fun stopPanel() {
        val previous = host
        host = null
        previous?.pause()
        verification?.cancel()
        deadline?.cancel()
        currentPanel.value.guest?.revoke()
        currentPanel.value = ChatPanel()
    }

    internal fun chooseDefault(group: String, enabled: Boolean) {
        val target = host ?: return
        if (group != visible || !online(state.value)) return
        target.chooseDefault(enabled)
        startPanel(target)
    }

    private fun failPanel(reason: String) {
        val target = host ?: return
        val s = target.state
        verification?.cancel()
        deadline?.cancel()
        target.pause()
        currentPanel.value.guest?.revoke()
        currentPanel.value = ChatPanel(visible, reason, s.revision, s.selection, target.localDefault)
        // Retire the failed attempt, but keep polling this visible group.
        // Navigation, a Sync hint or a new session cancels this wait as usual.
        verification = scope.launch {
            delay(10000)
            if (target === host && online(state.value)) startPanel(target)
        }
    }

    internal fun guestResult(guest: GuestLease, failure: String?) {
        if (guest !== panel.value.guest || !guest.active) return
        if (!online(state.value)) { stopPanel(); return }
        if (failure != null) { failPanel(failure); return }
        deadline?.cancel()
        currentPanel.value = panel.value.copy(status = "custom")
    }

    private fun startPanel(target: GroupSurface) {
        stopPanel()
        host = target
        currentPanel.value = ChatPanel(visible, "checking", target.state.revision, explicitDefault = target.localDefault)
        verification = scope.launch {
            while (isActive) {
                deadline = scope.launch { delay(15000); failPanel("timeout") }
                try {
                    if (target.revalidate()) {
                        deadline?.cancel()
                    } else {
                        val prior = panel.value
                        if (prior.content != null) {
                            prior.guest?.revoke()
                            currentPanel.value = ChatPanel(visible, "checking", target.state.revision)
                        }
                        target.refresh()
                        ensureActive()
                        if (!online(state.value)) { stopPanel(); return@launch }
                        val checked = target.state
                        val script = checked.content as? CheckedContent.Script
                        val status = when {
                            script != null -> "loading"
                            checked.content != null -> "declarative"
                            else -> checked.reason
                        }
                        if (script == null) deadline?.cancel()
                        currentPanel.value = ChatPanel(visible, status, checked.revision, checked.selection,
                            target.localDefault, checked.content, script?.let(::GuestLease))
                        if (script != null) panel.first { it.status != "loading" }
                    }
                } catch (error: Rejected) {
                    // A failed repeat authorization cannot keep the previous view.
                    if (isActive) failPanel(error.reason)
                    return@launch
                } catch (error: ApiFailure) {
                    if (isActive) {
                        failPanel(error.kind)
                        if (error.kind == "session_expired" && state.value.session === auth?.session) expire()
                    }
                    return@launch
                }
                delay(10000)
            }
        }
    }

    private fun isVisible(row: VisibleMessage): Boolean = row.conversation == visible &&
        state.value.messages.any { it[3] == "SENT" && it[4] == row.id && it[5] == row.seq.toString() && it[2] == row.text }

    private fun stopPoll(reason: String? = null) {
        val prior = currentPoll.value
        val awaitingVote = polls?.awaitingVote == true
        polls = null
        pollCheck?.cancel()
        pollDeadline?.cancel()
        currentPoll.value = reason?.let { PollPanel(failure = it, awaitingVote = awaitingVote) }
        prior?.guest?.revoke()
    }

    private fun failPoll(reason: String) {
        stopPoll(reason)
        reconcileChat()
    }

    internal fun pollGuestResult(guest: GuestLease, reason: String?) {
        val current = currentPoll.value ?: return
        if (current.guest !== guest || !guest.active) return
        if (!online(state.value)) { retireDetail(); return }
        if (reason != null) { failPoll(reason); return }
        currentPoll.value = current.copy(loaded = true)
    }

    private fun startPoll(owner: Auth, session: SendSession, row: VisibleMessage, ref: PluginReference) {
        stopPanel()
        currentPoll.value = PollPanel()
        val api = Polls(row, ref, pendingVotes,
            { path -> owner.chatRead(session, path) },
            { path, request, choice -> owner.chatVote(session, path, request, choice) })
        polls = api
        watchPoll(api) {
            val (view, script) = api.load()
            currentPoll.value = PollPanel(view, GuestLease(script))
            poll.first { it?.loaded == true }
        }
    }

    // Refresh until the dialog closes. A new check supersedes the old one. A
    // late reply cannot revive a retired view or borrow another account's vote.
    private fun watchPoll(api: Polls, initial: (suspend () -> Unit)? = null) {
        pollCheck?.cancel()
        pollDeadline?.cancel()
        pollCheck = scope.launch {
            try {
                if (initial != null) {
                    pollDeadline = scope.launch { delay(15000); failPoll("timeout") }
                    initial()
                    pollDeadline?.cancel()
                    delay(10000)
                }
                while (isActive) {
                    pollDeadline = scope.launch { delay(10000); failPoll("timeout") }
                    val previous = checkNotNull(poll.value?.view)
                    val fresh = api.refresh(previous.data)
                    ensureActive()
                    pollDeadline?.cancel()
                    val current = checkNotNull(poll.value)
                    val choice = if (fresh.data.canVote && fresh.state == "ready") current.view?.choice else fresh.choice
                    currentPoll.value = current.copy(view = fresh.copy(choice = choice))
                    delay(10000)
                }
            } catch (error: Rejected) {
                // A failed binding or ambiguous ballot leaves the original text readable.
                if (isActive) failPoll(error.reason)
            } catch (error: ApiFailure) {
                // Retire on network or protocol loss. Only expire the affected session.
                if (isActive) {
                    val expired = error.kind == "session_expired" && state.value.session === auth?.session
                    failPoll(error.kind)
                    if (expired) expire()
                }
            }
        }
    }

    private fun chatChanged() {
        val api = polls
        if (api == null) host?.let(::startPanel)
        else if (pollDeadline?.isActive == true) failPoll("authorization changed")
        else watchPoll(api)
    }

    internal fun chooseVote(view: PollView, choice: Int) {
        val current = poll.value ?: return
        if (!current.loaded || current.view !== view || !online(state.value) || choice !in 0..1 ||
            view.state != "ready" || !view.data.canVote) return
        currentPoll.value = current.copy(view = view.copy(choice = choice))
    }

    internal fun confirmVote(view: PollView) {
        val api = polls ?: return
        val current = poll.value ?: return
        val choice = view.choice ?: return
        if (!current.loaded || current.view !== view || !online(state.value) || !view.data.canVote ||
            view.state !in listOf("ready", "unconfirmed")) return
        currentPoll.value = current.copy(view = view.copy(state = "sending"))
        watchPoll(api) {
            val result = api.vote(view.data, choice)
            currentPoll.value = current.copy(view = result)
        }
    }

    private fun retireDetail() {
        lookup?.cancel()
        stopPoll()
        currentDetail.value = null
    }

    internal fun dismissDetail() {
        retireDetail()
        reconcileChat()
    }

    internal fun inspect(session: SendSession, row: VisibleMessage) {
        val owner = auth ?: return
        if (session !== state.value.session || !online(state.value) || !isVisible(row)) return
        dismissDetail()
        currentDetail.value = Detail(row, "loading")
        lookup = scope.launch {
            try {
                val ref = withContext(Dispatchers.Default) {
                    readHistory(row) { owner.chatRead(session, it) }
                }
                ensureActive()
                if (session !== state.value.session || !online(state.value) || !isVisible(row)) {
                    dismissDetail()
                    return@launch
                }
                currentDetail.value = Detail(row, if (ref == null) "text" else "plugin", ref)
                if (ref != null && host != null) startPoll(owner, session, row, ref)
            } catch (error: Rejected) {
                // Keep the committed TEXT and report the failed read separately.
                if (isActive) currentDetail.value = Detail(row, error.reason)
            } catch (error: ApiFailure) {
                if (isActive) {
                    currentDetail.value = Detail(row, error.kind)
                    if (error.kind == "session_expired" && session === auth?.session) expire()
                }
            }
        }
    }
    private var languageRevision=0L
    init{val revision=languageRevision;scope.launch{val language=withContext(Dispatchers.IO){preferences.loadLanguage()};if(revision==languageRevision)publish{it.copy(language=language)};try{val value=withContext(Dispatchers.IO){preferences.loadAppearance()};publish{it.copy(appearance=value)}}catch(e:Exception){fail(e);publish{it.copy(error="error.appearanceLoad")}}}}
    private val languageWrites=Mutex()
    fun language(value:String){if(!im.platform.client.ui.i18n.validLocale(value))return;val revision=++languageRevision;publish{it.copy(language=value,languageStored=true)};scope.launch{languageWrites.withLock{try{withContext(Dispatchers.IO){preferences.saveLanguage(value)};publish{if(revision==languageRevision)it.copy(languageStored=true)else it}}catch(e:Exception){fail(e);publish{if(revision==languageRevision)it.copy(languageStored=false)else it}}}}}
    private val appearanceWrites=Mutex()
    fun appearance(value:Appearance){publish{it.copy(appearance=value,error=null)};scope.launch{appearanceWrites.withLock{try{withContext(Dispatchers.IO){preferences.saveAppearance(value)}}catch(e:Exception){fail(e);publish{it.copy(error="Appearance could not be saved")}}}}}
    private suspend fun stop(preserveGroup:Boolean=false){retireChat();if(!preserveGroup)groupOperation=null;groupScanning=false;groupDirty=false;generation++;listRevision++;repository=null;friendCursor="";friendRevision++;activity.clear();refreshTimer?.cancel();refreshTimer=null;observers?.cancel();observers=null;val old=sync;sync=null;val offline=offlineRepository;offlineRepository=null;publish{WorkspaceState(groupSuccessRevision=if(preserveGroup)it.groupSuccessRevision else 0,groupPending=if(preserveGroup)groupOperation else null,groups=if(preserveGroup)it.groups else emptyList(),groupStatus=if(preserveGroup&&groupOperation!=null)"unconfirmed" else "",language=it.language,languageStored=it.languageStored,appearance=it.appearance,endpoint=it.endpoint,busy=it.busy)};withContext(Dispatchers.IO){socketChange.withLock {old?.dispose()};offline?.close()}}
    private fun fail(e:Exception,active:Boolean=true){if(e !is ApiFailure && e !is SyncFailure && e !is WireFailure && e !is SendStorageFailure && e !is java.io.IOException && e !is java.security.GeneralSecurityException)throw e;if(!active)return;publish{it.copy(error=if(e is ApiFailure)e.message else "Operation unavailable")};if(e is ApiFailure&&e.kind=="session_expired")expire()}
    private fun accountRepository(account:String):Repository {
        // Preserve the existing initialization failure projection at its actual
        // invocation. No Repository operation, write recovery or SQL changes.
        val repo=try {Repository(getApplication(),account)}catch(error:android.database.sqlite.SQLiteException){throw SendStorageFailure(error)}
        try {repo.initialize()}catch(error:android.database.sqlite.SQLiteException){throw SendStorageFailure(error)}
        return repo
    }
    private suspend fun bind(session:SendSession,op:Long){
        if (op != operation) return
        val prior = state.value.session
        // Only unchanged sessions keep explicit defaults and unresolved vote identities.
        // Readers and guests always retire, including during token rotation.
        val unchanged = prior?.userId == session.userId && prior.sessionId == session.sessionId &&
            prior.sessionEpoch == session.sessionEpoch && state.value.endpoint == auth?.endpoint
        val defaults = if (unchanged) surfaces.filterValues { it.localDefault }.keys else emptySet()
        val votes = if (unchanged) pendingVotes.toMap() else emptyMap()
        stop(prior?.userId == session.userId)
        if (op != operation) return
        val g = generation
        val authOwner = checkNotNull(auth)
        val repo=withContext(Dispatchers.IO){accountRepository(session.userId)}
        if(g!=generation || op!=operation){repo.close();return}
        pendingVotes.putAll(votes)
        for (group in defaults) {
            surfaces[group] = newSurface(group, session, authOwner).apply { chooseDefault(true) }
        }
        val send=SendViewModel(repo,session,factory={url,open,message,end->Wss(url,open,{raw->
            val frame=try{SendWire.decode(raw)}catch(_:WireFailure){null}
            if(frame?.type=="session.revoked" || frame?.type=="auth.ack" && frame.payload["status"]=="rejected")scope.launch{if(g==generation)expire()}else message(raw)
        },end)},ownsRepository=true)
        repository=repo;val owner=SyncViewModel(send,repo,SyncHttps(state.value.endpoint,session)) { group ->
            scope.launch {
                if (g == generation && visible == group && online(state.value)) chatChanged()
            }
        };sync=owner
        val ids=withContext(Dispatchers.IO){repositoryRead {repo.conversationIds()}};if(g!=generation || op!=operation)return;publish{it.copy(session=session,conversations=ids,selected="",error=null)}
        observers=scope.launch {
            launch{send.state.collect{s->if(g==generation){publish{it.copy(connection=s.connection,error=s.error?:it.error)};updateList(repo,g)}}}
            launch{owner.state.collect{s->if(g==generation){publish{it.copy(sync=s.status,unavailable=s.unavailable,error=s.error?.let{"Sync "+it}?:it.error)};if(s.error=="authentication")expire();if(s.status=="idle"){updateList(repo,g);refreshFriends(repo,g);refreshGroups()}}}}
        }
        updateList(repo,g);if(g!=generation)return
        send.connect(state.value.endpoint.replaceFirst("https:","wss:")+"/v1/ws")
        refreshTimer=scope.launch{while(isActive){delay(30000);if(g==generation && auth?.needsRefresh()==true && !state.value.busy)refresh()}}
        try{val profile=authOwner.profile();if(g!=generation || op!=operation)return;publish{it.copy(profile=profile)};refreshFriends(repo,g);refreshGroups()}catch(e:Exception){if(g==generation&&op==operation&&authOwner===auth&&state.value.friendsStatus=="loading")publish{it.copy(friendsStatus="error")};fail(e,g==generation && op==operation)}
    }
    private suspend fun refreshFriends(repo:Repository,g:Long){
        val owner=auth?:return;val revision=++friendRevision
        try{val cursor=withContext(Dispatchers.IO){repositoryRead {repo.cursor()}};if(g!=generation||cursor==friendCursor)return
            publish{it.copy(friendsStatus="loading")};val friends=owner.friends();if(g!=generation||owner!==auth||revision!=friendRevision)return
            friendCursor=cursor;publish{it.copy(friends=friends,friendsStatus="ready")};updateList(repo,g)
        }catch(e:CancellationException){throw e}catch(e:Exception){if(g==generation&&owner===auth&&revision==friendRevision)publish{it.copy(friendsStatus="error")};fail(e,g==generation&&revision==friendRevision)}
    }
    private suspend fun updateList(repo:Repository,g:Long){
        val revision=++listRevision
        try {val friendIds=state.value.friends.map{it.directConversationId}+state.value.groups.map{it.conversationId};val localActivity=activity.toMap()
            val entries=withContext(Dispatchers.IO){(repositoryRead {repo.conversationIds()}+friendIds).distinct().map{id->val rows=repositoryRead {repo.messages(id)};val time=rows.mapNotNull{it[6]?.let{v->java.time.Instant.parse(v).toEpochMilli()}}.maxOrNull()?:0L;Triple(id,ConversationPreview(rows.lastOrNull()?.get(2)?:"",maxOf(time,localActivity[id]?:0L)),rows)}}
            if(g!=generation||revision!=listRevision)return
            val previews=entries.associate{it.first to it.second};val ids=previews.keys.sortedWith(compareByDescending<String>{previews[it]!!.time}.thenBy{it});publish{it.copy(conversations=ids,previews=previews,messages=entries.find{row->row.first==it.selected}?.third?:emptyList())}
        }catch(e:CancellationException){throw e}catch(e:Exception){fail(e,g==generation&&revision==listRevision);if(g==generation&&revision==listRevision)publish{it.copy(error="Conversation history unavailable")}}
    }
    fun register(username:String,password:String,confirmation:String){
        if(state.value.busy)return
        if(password!=confirmation){publish{it.copy(error="Passwords do not match")};return}
        if(!Regex("^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$").matches(username)||password.codePointCount(0,password.length) !in 12..256){publish{it.copy(error="Use a 3–64 character username and a 12–256 character password")};return}
        val op=++operation;publish{it.copy(busy=true,error=null,registered=false)}
        scope.launch{try{Auth(state.value.endpoint,preferences).register(username,password);if(op==operation)publish{it.copy(registered=true)}}catch(e:CancellationException){throw e}catch(e:Exception){fail(e,op==operation)}finally{if(op==operation)publish{it.copy(busy=false)}}}
    }
    fun login(endpoint:String,username:String,password:String){if(state.value.busy)return;val op=++operation;scope.launch{publish{it.copy(busy=true,error=null)};try{stop();withContext(Dispatchers.IO){auth?.clear()};if(op!=operation)return@launch;val base=serverOrigin(endpoint);publish{it.copy(endpoint=base)};val owner=Auth(base,preferences);auth=owner;val session=owner.login(username,password);if(op==operation)bind(session,op)}catch(e:Exception){fail(e,op==operation)}finally{if(op==operation)publish{it.copy(busy=false)}}}}
    fun restore(endpoint:String){if(state.value.busy)return;val op=++operation;scope.launch{publish{it.copy(busy=true,error=null)};try{stop();val g=generation;val base=serverOrigin(endpoint);publish{it.copy(endpoint=base)};val owner=Auth(base,preferences);auth=owner;val account=withContext(Dispatchers.IO){owner.savedAccount()};if(op!=operation)return@launch;if(account==null){publish{it.copy(error="No saved session for this server")};return@launch};val repo=withContext(Dispatchers.IO){accountRepository(account)};val ids=withContext(Dispatchers.IO){repositoryRead {repo.conversationIds()}};val selected="";val messages=withContext(Dispatchers.IO){if(selected.isNotEmpty())repositoryRead {repo.messages(selected)}else emptyList()};if(op!=operation){repo.close();return@launch};offlineRepository=repo;publish{it.copy(offlineAccount=account,conversations=ids,selected=selected,messages=messages,error="Showing saved history while the secure session resumes")};updateList(repo,g);val session=withContext(Dispatchers.IO){owner.refresh()};if(op==operation)bind(session,op)}catch(e:Exception){fail(e,op==operation)}finally{if(op==operation)publish{it.copy(busy=false)}}}}
    fun refresh(){if(state.value.busy)return;val owner=auth?:return;val op=++operation;val g=generation;scope.launch{publish{it.copy(busy=true,error=null)};try{val session=withContext(Dispatchers.IO){owner.refresh()};if(op==operation)bind(session,op)}catch(e:Throwable){
        var failure=e
        if(op==operation && owner===auth && g==generation && owner.session==null){auth=null;try{withContext(NonCancellable){stop()}}catch(cleanup:Throwable){if(cleanup!==e)failure=IllegalStateException("Refresh and retirement failed",e).also{it.addSuppressed(cleanup)}}}
        if(failure is Exception)fail(failure,op==operation)else throw failure
    }finally{if(op==operation)publish{it.copy(busy=false)}}}}
    fun expire(){val op=++operation;val owner=auth;auth=null;scope.launch{stop();try{withContext(Dispatchers.IO){owner?.clear()};if(op==operation)publish{it.copy(busy=false,error="Session expired. Sign in again.")}}catch(e:Exception){fail(e,op==operation);if(op==operation)publish{it.copy(busy=false,error="error.cleanup")}}}}
    fun logout(){val op=++operation;scope.launch{publish{it.copy(busy=true)};val owner=auth;auth=null;val remote=async(Dispatchers.IO){try{owner?.logout();null}catch(e:CancellationException){throw e}catch(e:Exception){e}};stop();try{remote.await()?.let{throw it};if(op==operation)publish{it.copy(error=null)}}catch(e:Exception){fail(e,op==operation)}finally{if(op==operation)publish{it.copy(busy=false)}}}}
    fun closeConversation(){hideChat();publish{it.copy(selected="",messages=emptyList())}}
    fun open(id:String){if(id!=visible)hideChat();val owner=sync;val offline=offlineRepository;val g=generation;publish{it.copy(selected=id,messages=emptyList(),error=null)};scope.launch{try{if(offline!=null){val messages=withContext(Dispatchers.IO){repositoryRead {offline.messages(id)}};if(g==generation&&state.value.selected==id)publish{it.copy(messages=messages)}}else owner?.openConversation(id)}catch(e:Exception){fail(e,g==generation);if(g==generation)publish{it.copy(error="Sync unavailable; showing local history")}}}}
    fun send(text:String){val owner=sync?:return;val c=state.value.selected;val g=generation;scope.launch{try{withContext(Dispatchers.IO){owner.send.send(c,text)};if(g==generation){activity[c]=System.currentTimeMillis();repository?.let{updateList(it,g)}}}catch(e:Exception){fail(e,g==generation);if(g==generation)publish{it.copy(error="Message could not be saved")}}}}
    fun retry(id:String){val owner=sync?:return;val c=state.value.selected;val g=generation;scope.launch{try{withContext(Dispatchers.IO){owner.send.retry(c,id)}}catch(e:Exception){fail(e,g==generation);if(g==generation)publish{it.copy(error="Retry unavailable")}}}}
    fun disconnect() = changeConnection(false)
    fun reconnect() = changeConnection(true)

    private fun changeConnection(connect: Boolean) {
        val owner = sync ?: return
        stopPanel()
        retireDetail()
        scope.launch {
            try {
                // Both operations can close a live TLS socket, which writes on
                // Android. Keep the view retired through the switch and serialize
                // it with subsequent user actions and account disposal.
                socketChange.withLock {
                    if (owner !== sync) return@launch
                    val url = state.value.endpoint.replaceFirst("https:", "wss:") + "/v1/ws"
                    withContext(Dispatchers.IO) {
                        if (connect) owner.send.connect(url) else owner.send.disconnect()
                    }
                }
                if (connect && owner === sync) {
                    reconcileChat()
                    owner.synchronize()
                }
            } catch (e: Exception) {
                fail(e, owner === sync)
                if (owner === sync) publish { it.copy(error = "Connection unavailable") }
            }
        }
    }
    fun search(query:String){val owner=auth?:return;val g=generation;publish{it.copy(busy=true,results=emptyList(),searchComplete=false,error=null)};scope.launch{try{val results=owner.search(query);if(g==generation)publish{it.copy(results=results,searchComplete=true)}}catch(e:Exception){fail(e,g==generation)}finally{if(g==generation)publish{it.copy(busy=false)}}}}
    fun add(id:String){val owner=auth?:return;val g=generation;publish{it.copy(busy=true,error=null)};scope.launch{var revision:Long?=null;try{val c=owner.add(id);if(g!=generation||owner!==auth)return@launch;revision=++friendRevision;publish{it.copy(friendsStatus="loading")};val friends=owner.friends();if(g==generation&&owner===auth){if(revision==friendRevision)publish{it.copy(friends=friends,friendsStatus="ready",conversations=(it.conversations+c).distinct())};open(c)}}catch(e:Exception){if(revision!=null&&g==generation&&owner===auth&&revision==friendRevision)publish{it.copy(friendsStatus="error")};fail(e,g==generation)}finally{if(g==generation)publish{it.copy(busy=false)}}}}
    private var groupOperation:GroupOperation?=null
    private var groupScanning=false;private var groupDirty=false
    fun createGroup(ids:List<String>,conversation:String?){val session=state.value.session?:return;if(state.value.groupBusy||groupOperation!=null)return
        groupOperation=GroupOperation(session.userId,java.util.UUID.randomUUID().toString(),GroupWire.targets(ids,session.userId).toList(),conversation);retryGroup()}
    fun retryGroup(){val op=groupOperation?:return;val owner=auth?:return;val session=state.value.session?:return;val g=generation;if(op.account!=session.userId||state.value.groupBusy)return
        publish{it.copy(groupPending=op,groupBusy=true,groupStatus="loading",groupError="")};scope.launch{try{val c=GroupHttp(owner).mutate(op);if(g!=generation)return@launch;groupOperation=null;publish{it.copy(groupPending=null,groupBusy=false,groupStatus="success",groupSuccessRevision=it.groupSuccessRevision+1)};open(c);refreshGroups()}
        catch(e:CancellationException){throw e}catch(e:Exception){fail(e,g==generation);if(g==generation){val rejected=e is ApiFailure&&e.kind in listOf("VALIDATION_FAILED","AUTHORIZATION_DENIED","GROUP_REQUEST_CONFLICT");if(rejected)groupOperation=null;publish{it.copy(groupPending=groupOperation,groupBusy=false,groupStatus=if(rejected)"rejected"else"unconfirmed",groupError=if(e is ApiFailure)e.kind else "protocol")}}}}
    }
    private suspend fun refreshGroups(){val owner=auth?:return;val g=generation;if(state.value.session==null)return;groupDirty=true;if(groupScanning)return;groupScanning=true
        try{val http=GroupHttp(owner);while(groupDirty&&g==generation){groupDirty=false;var c="";var u="";val rows=linkedMapOf<String,MemberRow>();var last:MemberRow?=null
            while(true){val page=http.members(c,u);if(g!=generation)return;for(row in page.items){val prior=last;if(prior?.conversationId==row.conversationId&&(prior.kind!=row.kind||prior.createdBy!=row.createdBy||prior.createdAt!=row.createdAt))throw im.platform.client.send.WireFailure();rows[row.conversationId+"/"+row.user.userId]=row;last=row};if(!page.more)break;c=page.afterConversation;u=page.afterMember}
            publish{it.copy(groups=rows.values.filter{row->row.kind=="GROUP"},groupError="")};repository?.let{updateList(it,g)}
        }}catch(e:CancellationException){throw e}catch(e:Exception){fail(e,g==generation);if(g==generation)publish{it.copy(groupError=if(e is ApiFailure)e.kind else "protocol")}}
        finally{if(g==generation)groupScanning=false}
    }
    override fun onCleared(){retireChat();generation++;observers?.cancel();refreshTimer?.cancel();val owner=sync;val offline=offlineRepository;sync=null;offlineRepository=null;scope.launch{try{withContext(Dispatchers.IO){owner?.dispose();offline?.close()}}finally{scope.cancel()}}}
}
