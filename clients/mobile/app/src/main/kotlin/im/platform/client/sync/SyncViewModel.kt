package im.platform.client.sync
import androidx.lifecycle.ViewModel
import im.platform.client.send.SendStorageFailure
import im.platform.client.send.repositoryRead
import im.platform.client.send.SendViewModel
import im.platform.client.send.SendSession
import im.platform.client.send.Wire as SendWire
import im.platform.client.storage.Repository
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.util.concurrent.atomic.AtomicBoolean

data class SyncState(val status:String="idle",val error:String?=null,val unavailable:List<String> = emptyList())
class SyncViewModel(val send:SendViewModel,private val repo:Repository,private val http:SyncHttps,
                    private val onGroupHint: ((String) -> Unit)? = null):ViewModel() {
    private val scope=CoroutineScope(SupervisorJob()+Dispatchers.IO)
    @Volatile private var opened=""
    private val lock=Mutex();private val pending=AtomicBoolean(false)
    @Volatile private var generation=0L
    @Volatile private var retired=false
    @Volatile private var stopped=false
    @Volatile private var pull:Job?=null
    private val mutableState=MutableStateFlow(SyncState())
    val state:StateFlow<SyncState> = mutableState.asStateFlow()
    private val detach:()->Unit
    init {
        require(send.matchesRepository(repo) && http.matchesSession {send.matchesSession(it)}) {"Mismatched Sync session"}
        detach=send.observeDelivery {_,_->if(send.state.value.connection=="ready")enqueue()}
        scope.launch {
            var ready=false
            send.state.collect {s->
                val now=s.connection=="ready"
                if(!now && ready){generation++;pending.set(false);pull?.cancel();if(!stopped)mutableState.value=SyncState(unavailable=mutableState.value.unavailable)}
                if(now && !ready && !stopped)enqueue()
                ready=now
            }
        }
        scope.launch {while(isActive){delay(10000);if(send.state.value.connection=="ready" && !stopped && pull==null)enqueue()}}
    }
    private fun enqueue(){scope.launch {try{synchronize()}catch(_:SyncFailure){/* Known Sync failure remains in state. */}catch(_:SendStorageFailure){/* Known native storage failure remains in state. */}}}
    suspend fun openConversation(c:String){val selected=SendWire.uuid(c);send.openConversation(selected);opened=selected;synchronize()}
    suspend fun synchronize() {
        if(retired || stopped)return;pending.set(true)
        lock.withLock {
            if(!pending.getAndSet(false) || retired || stopped)return
            val g=generation;val job=currentCoroutineContext()[Job];pull=job
            fun active()=!retired && !stopped && generation==g && job?.isActive!=false
            val unavailable=mutableListOf<String>();mutableState.value=SyncState("syncing")
            try {
                while(active()){
                    val cursor=repositoryRead {repo.cursor()};val page=http.user(cursor);if(!active())return
                    send.mergeUserPage(page.events,page.nextCursor,cursor,::active);if(!active())return
                    // Only committed metadata can prompt a fresh authorized GET.
                    onGroupHint?.let { notify ->
                        page.events.filter { it.kind == "plugin.changed" || it.kind == "membership.changed" }
                            .map { it.subjectId }.distinct().forEach(notify)
                    }
                    if(!page.hasMore)break;if(repositoryRead {repo.cursor()}==cursor)throw SyncFailure("protocol")
                }
                for(c in (repositoryRead {repo.conversationIds()}+listOfNotNull(opened.takeIf {it.isNotEmpty()})).distinct()){
                    try {
                        while(active()){
                            val after=repositoryRead {repo.contiguous(c)};val page=http.conversation(c,after);if(!active())return
                            send.mergeMessages(page.messages,::active);if(!active())return
                            if(!page.hasMore)break;if(repositoryRead {repo.contiguous(c)}<=after)throw SyncFailure("protocol")
                        }
                    }catch(error:SyncFailure){if(error.kind=="unavailable"){unavailable.add(c);continue};throw error}
                }
                if(active())mutableState.value=SyncState(unavailable=unavailable.toList())
            }catch(error:Exception){
                if(error is CancellationException)throw error
                if(error !is SyncFailure && error !is SendStorageFailure)throw error
                if(!active())return
                val kind=if(error is SendStorageFailure)"storage"else (error as SyncFailure).kind
                if(kind=="authentication"){stopped=true;generation++;send.disconnect()}
                mutableState.value=SyncState("failed",kind,unavailable.toList());throw error
            }finally{if(pull===job)pull=null}
        }
    }
    suspend fun dispose(){
        if(retired)return;retired=true;generation++;detach();scope.coroutineContext[Job]?.cancelAndJoin()
        pull?.cancelAndJoin();mutableState.value=SyncState("retired");send.dispose()
    }
    override fun onCleared(){retired=true;generation++;detach();pull?.cancel();scope.launch {try {pull?.cancelAndJoin();send.dispose()} finally {scope.cancel()}}}
}
suspend fun accountSync(context:android.content.Context,session:SendSession,endpoint:String):SyncViewModel=withContext(Dispatchers.IO){
    val http=SyncHttps(endpoint,session);val repository=Repository(context,session.userId)
    try{repository.initialize();SyncViewModel(SendViewModel(repository,session,ownsRepository=true),repository,http)}
    catch(error:Exception){repository.close();throw error}
}
