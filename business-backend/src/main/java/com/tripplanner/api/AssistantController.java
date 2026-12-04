package com.tripplanner.api;

import com.tripplanner.agent.AgentClient;
import com.tripplanner.domain.*;
import com.tripplanner.persistence.*;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.transaction.support.TransactionTemplate;
import org.slf4j.MDC;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

@RestController
@RequestMapping("/api/assistant/conversations")
public class AssistantController {
  @org.springframework.beans.factory.annotation.Autowired private PlanningInputService planning;
  @org.springframework.beans.factory.annotation.Autowired private AssistantClarificationService clarifications;
  @org.springframework.beans.factory.annotation.Autowired private OutboundActorContext actors;
  @org.springframework.beans.factory.annotation.Autowired private com.tripplanner.security.AccountAccess accounts;
  @org.springframework.beans.factory.annotation.Autowired private org.springframework.jdbc.core.JdbcTemplate database;
  private final AssistantMapper conversations; private final HistoryMapper history;
  private final TaskService tasks; private final AgentClient agent; private final JsonMapper json;
  private final TransactionTemplate tx;
  private final TripLedgerService ledger; private final BusinessMetrics metrics;
  public AssistantController(AssistantMapper conversations,HistoryMapper history,TaskService tasks,AgentClient agent,JsonMapper json,TransactionTemplate tx,TripLedgerService ledger,BusinessMetrics metrics){
    this.conversations=conversations;this.history=history;this.tasks=tasks;this.agent=agent;this.json=json;this.tx=tx;this.ledger=ledger;this.metrics=metrics;
  }

  @PostMapping public Object create(HttpServletRequest req,@RequestBody(required=false) ObjectNode body){
    long uid=UsersController.uid(req); String id=UUID.randomUUID().toString();
    String title=body==null?"旅行助手":body.path("title").asText("旅行助手").strip();
    if(title.isBlank()||title.length()>160) throw new ApiException(422,"会话标题无效");
    Long trip=body!=null&&body.path("active_trip_id").canConvertToLong()?body.path("active_trip_id").asLong():null;
    if(trip!=null)regularTrip(uid,trip);
    if(trip!=null){
      var existing=conversations.latestForTrip(uid,trip);
      if(existing!=null){
        String existingId=existing.get("id").toString(); conversations.touch(uid,existingId,trip);
        return Map.of("success",true,"id",existingId,"reused",true);
      }
    }
    var row=new HashMap<String,Object>(); row.put("id",id); row.put("user_id",uid); row.put("title",title); row.put("active_trip_id",trip);
    conversations.conversation(row);
    return Map.of("success",true,"id",id);
  }

  @GetMapping public Object list(HttpServletRequest req){return Map.of("success",true,"data",conversations.list(UsersController.uid(req)));}
  @GetMapping("/{id}/messages") public Object messages(HttpServletRequest req,@PathVariable String id){
    long uid=UsersController.uid(req); owned(uid,id); return Map.of("success",true,"data",conversations.messages(uid,id),"clarification",clarifications.snapshot(uid,id));
  }

  @PostMapping("/{id}/messages")
  @ResponseStatus(org.springframework.http.HttpStatus.ACCEPTED)
  public Object message(HttpServletRequest req,@PathVariable String id,@RequestHeader(value="Idempotency-Key",required=false)String key,@RequestBody ObjectNode body){
    long uid=UsersController.uid(req); var conversation=owned(uid,id);
    String content=body.path("content").asText("").strip(),mode=body.path("mode").asText("");
    if(content.isBlank()||content.length()>500||!Set.of("research","revise","auto").contains(mode)) throw new ApiException(422,"Agent 操作无效");
    save(id,uid,"user",content,"","");
    int clarificationRevision=0;
    if(mode.equals("auto")){
      Long activeTrip=conversation.get("active_trip_id") instanceof Number n?n.longValue():null;
      if(activeTrip==null)throw new ApiException(422,"请从我的行程中发起对话");
      var active=regularTrip(uid,activeTrip);
      if(body.path("city").asText("").isBlank()) body=((ObjectNode)body.deepCopy()).put("city",active.get("city").toString());
      var resolved=clarifications.resolve(uid,id,active,content,key,combined->agent.post("/capabilities/assistant-intent",Map.of(
          "content",combined,"travel_days",((Number)active.get("travel_days")).intValue())).path("data"));
      if("accepted".equals(resolved.status()))return Map.of("success",true,"status","accepted","task_id",resolved.taskId(),"cached",true);
      var classified=resolved.intent();
      if(Set.of("needs_clarification","cancelled").contains(resolved.status())){
        String reply=resolved.reply();
        save(id,uid,"assistant",reply,"clarification","");
        return Map.of("success",true,"status",resolved.status(),"message",reply,"intent",classified,"clarification",clarifications.snapshot(uid,id));
      }
      if("read_only".equals(classified.path("operation").asText())) mode="research";
      else {
        mode="revise";
        content=resolved.content();
        clarificationRevision=resolved.revision();
        body=body.deepCopy().put("record_id",activeTrip)
            .put("version",((Number)active.get("version")).intValue())
            .put("day_index",classified.path("target_day").asInt(-1));
        body.set("intent",classified.deepCopy());
      }
    }
    if(mode.equals("research")){
      String city=body.path("city").asText("");
      Long activeTrip=conversation.get("active_trip_id") instanceof Number n?n.longValue():null;
      if(activeTrip==null)throw new ApiException(422,"请从我的行程中发起攻略问答");
      String context="";
      var trip=history.owned(uid,activeTrip);
      if(trip==null)throw new ApiException(404,"行程不存在");
      context=tripContext(trip);
      var result=agent.post("/capabilities/research",Map.of("city",city,"query",content,"trip_context",context));
      var data=result.path("data");
      String answer=data.path("answer").asText("").strip();
      if(answer.isBlank()) answer="当前没有取得可展示的攻略回答，请稍后重试。";
      saveResearch(id,uid,answer,data);
      return Map.of("success",true,"status","completed","message",answer,"data",data);
    }
    ObjectNode request;
    ObjectNode revision=json.createObjectNode();
    Long activeTrip=null;
    long recordId=body.path("record_id").asLong(0); var row=regularTrip(uid,recordId);
    if(!(conversation.get("active_trip_id") instanceof Number boundTrip)||boundTrip.longValue()!=recordId)
      throw new ApiException(409,"会话与原行程不匹配");
    activeTrip=recordId;
    int currentVersion=((Number)row.get("version")).intValue();
    int dayIndex=body.path("day_index").asInt(-1);
    if(dayIndex<0||dayIndex>=((Number)row.get("travel_days")).intValue())
      throw new ApiException(422,"改排日期无效");
    if(body.has("version")&&body.path("version").asInt(0)!=currentVersion)
      throw new ApiException(409,"原行程版本已变化，请重新加载","VERSION_CONFLICT");
    request=request(row); revision.put("assistant_conversation_id",id).put("record_id",recordId)
        .put("version",currentVersion).put("day_index",dayIndex).put("instruction",content);
    if(body.path("intent").isObject()) revision.set("intent",body.path("intent").deepCopy());
    for(String field:List.of("planning_revision","revision_scope"))if(body.has(field))revision.set(field,body.path(field).deepCopy());
    String taskKey=key==null?UUID.randomUUID().toString():key;
    ObjectNode created=clarificationRevision>0
        ?clarifications.submit(uid,id,clarificationRevision,taskKey,()->tasks.submit(uid,request,taskKey,req.getHeader("X-Request-ID"),revision))
        :tasks.submit(uid,request,taskKey,req.getHeader("X-Request-ID"),revision);
    String taskId=created.path("data").path("id").asText(""); save(id,uid,"system_event","已创建智能规划任务","trip_task",taskId);
    conversations.touch(uid,id,activeTrip); return Map.of("success",true,"status","accepted","task_id",taskId);
  }

  @PostMapping(path="/{id}/messages/stream",produces="text/event-stream")
  public SseEmitter researchStream(HttpServletRequest req,@PathVariable String id,@RequestBody ObjectNode body){
    long uid=UsersController.uid(req); var conversation=owned(uid,id);
    String content=body.path("content").asText("").strip(),mode=body.path("mode").asText("");
    if(content.isBlank()||content.length()>500||!"research".equals(mode))
      throw new ApiException(422,"流式接口仅支持攻略问答");
    Long activeTrip=conversation.get("active_trip_id") instanceof Number n?n.longValue():null;
    if(activeTrip==null)throw new ApiException(422,"请从我的行程中发起攻略问答");
    var trip=history.owned(uid,activeTrip);
    if(trip==null)throw new ApiException(404,"行程不存在");
    String city=body.path("city").asText(""),context=tripContext(trip);
    save(id,uid,"user",content,"","");
    conversations.touch(uid,id,activeTrip);

    var emitter=new SseEmitter(30000L);
    var worker=new AtomicReference<Thread>();
    Runnable cancel=()->{var running=worker.get();if(running!=null)running.interrupt();};
    emitter.onCompletion(cancel); emitter.onTimeout(cancel); emitter.onError(ignored->cancel.run());
    String requestId=BusinessAuditService.safeRequestId(req.getHeader("X-Request-ID"));
    String operation=actors.register("user",uid,"model");
    worker.set(Thread.startVirtualThread(()->{
      try(var ignored=MDC.putCloseable("request_id",requestId);var actorScope=MDC.putCloseable("outbound_operation",operation)){
        agent.stream("/capabilities/research/stream",Map.of("city",city,"query",content,"trip_context",context),
            Duration.ofSeconds(25),(event,data)->{
              try{
                accounts.requireActive(uid);
                if("result".equals(event)){
                  String answer=data.path("answer").asText("").strip();
                  if(!answer.isBlank())saveResearch(id,uid,answer,data);
                }
                emitter.send(SseEmitter.event().name(event).data(data));
              }catch(IOException ex){throw new RuntimeException(ex);}
            });
        emitter.complete();
      }catch(Exception ex){
        try{emitter.send(SseEmitter.event().name("error").data(Map.of(
            "code","AGENT_UNAVAILABLE","message","攻略问答暂不可用，请稍后重试")));}catch(Exception ignored){}
        emitter.complete();
        if(ex instanceof InterruptedException)Thread.currentThread().interrupt();
      }
    }));
    return emitter;
  }

  @GetMapping("/{id}/proposals/{recordId}")
  public Object proposal(HttpServletRequest req,@PathVariable String id,@PathVariable long recordId){
    long uid=UsersController.uid(req);owned(uid,id);
    var proposal=history.owned(uid,recordId);if(proposal==null)throw new ApiException(404,"提案不存在");
    var quality=json.readTree(proposal.get("quality_json").toString());
    if(!id.equals(quality.path("assistant_conversation_id").asText()))throw new ApiException(404,"提案不存在");
    var parent=quality.path("revision_parent");var base=history.owned(uid,parent.path("record_id").asLong());
    var reasons=new ArrayList<String>();
    if(!"pending".equals(quality.path("assistant_proposal_status").asText()))reasons.add("PROPOSAL_NOT_PENDING");
    if(base==null)reasons.add("PARENT_MISSING");else{
      if(((Number)base.get("version")).intValue()!=parent.path("version").asInt())reasons.add("VERSION_CONFLICT");
      if(parent.has("planning_revision")&&((Number)base.get("planning_revision")).intValue()!=parent.path("planning_revision").asInt())reasons.add("PLANNING_INPUT_CONFLICT");
    }
    var proposedPlan=PlanningInputService.stableIds((ObjectNode)json.readTree(proposal.get("plan_json").toString()));
    try{planning.validateProposalValidity(proposedPlan,quality);}catch(ApiException ex){reasons.add(ex.code);}
    var diff=base==null?json.createObjectNode():planning.differences(PlanningInputService.stableIds((ObjectNode)json.readTree(base.get("plan_json").toString())),proposedPlan);
    return Map.of("success",true,"data",Map.of("diff",diff,"dependencies",parent,"stale",!reasons.isEmpty(),"invalidation_reason",String.join(",",reasons),"quality",quality,"revision_scope",quality.path("revision_scope")));
  }

  @PostMapping("/{id}/proposals/{recordId}/confirm")
  public Object confirm(HttpServletRequest req,@PathVariable String id,@PathVariable long recordId,
      @RequestHeader("If-Match") int version){
    long uid=UsersController.uid(req);
    var proposal=pendingProposal(uid,id,recordId,version);
    var quality=(ObjectNode)json.readTree(proposal.get("quality_json").toString());
    var plan=(ObjectNode)json.readTree(proposal.get("plan_json").toString());
    String validated=quality.path("validated_outcome").asText("draft");
    if(!Set.of("complete","degraded","draft").contains(validated))
      throw new ApiException(409,"助手方案质量状态无效");
    var parent=quality.path("revision_parent");
    long target=parent.path("record_id").asLong(0);
    int targetVersion=parent.path("version").asInt(0);
    if(target<=0||target==recordId||targetVersion<1)throw new ApiException(409,"助手方案缺少原行程版本");
    var appliedQuality=quality.deepCopy();
    appliedQuality.put("outcome",validated);
    for(String field:List.of("validated_outcome","assistant_confirmation_required","assistant_conversation_id",
        "assistant_proposal_status","revision_parent"))appliedQuality.remove(field);
    var resolvedQuality=quality.deepCopy();
    resolvedQuality.put("assistant_confirmation_required",false).put("assistant_proposal_status","confirmed")
        .put("applied_to",target);
    resolvedQuality.remove("revision_parent");
    tx.executeWithoutResult(s->{
      if(parent.has("planning_revision"))planning.checkRevision(uid,target,parent.path("planning_revision").asInt());
      var scope=quality.path("revision_scope");
      if(scope.isObject())planning.protect(uid,target,plan,scope,true);
      else planning.protect(uid,target,plan,json.createObjectNode(),false);
      if(history.update(Map.of("id",recordId,"user_id",uid,"version",version,
          "plan_json",json.writeValueAsString(plan),"quality_json",json.writeValueAsString(resolvedQuality)))!=1)
        throw new ApiException(409,"助手方案版本冲突","VERSION_CONFLICT");
      if(history.update(Map.of("id",target,"user_id",uid,"version",targetVersion,
          "plan_json",json.writeValueAsString(plan),"quality_json",json.writeValueAsString(appliedQuality)))!=1)
        throw new ApiException(409,"原行程已变更，请重新生成助手方案","VERSION_CONFLICT");
      // A fact can expire while either update waits for a row lock.
      planning.validateProposalValidity(plan,quality);
      history.outbox(target,uid,"draft".equals(validated)?"delete":"upsert");
      ledger.capture(uid,target,"assistant_confirm",req.getHeader("X-Request-ID"));
      ledger.capture(uid,recordId,"assistant_proposal_confirm",req.getHeader("X-Request-ID"));
      metrics.recordAssistantProposalAfterCommit("confirmed");
      metrics.recordPlanOutcomeAfterCommit(validated);
    });
    return Map.of("success",true,"id",target,"version",targetVersion+1,"data",plan,"quality",appliedQuality,
        "message","已确认并保存助手方案");
  }

  @PostMapping("/{id}/proposals/{recordId}/discard")
  public Object discard(HttpServletRequest req,@PathVariable String id,@PathVariable long recordId,
      @RequestHeader("If-Match") int version){
    long uid=UsersController.uid(req);
    var proposal=pendingProposal(uid,id,recordId,version);
    var quality=(ObjectNode)json.readTree(proposal.get("quality_json").toString());
    quality.put("assistant_confirmation_required",false).put("assistant_proposal_status","discarded");
    tx.executeWithoutResult(s->{
      if(history.update(Map.of("id",recordId,"user_id",uid,"version",version,
          "plan_json",proposal.get("plan_json"),"quality_json",json.writeValueAsString(quality)))!=1)
        throw new ApiException(409,"助手方案版本冲突","VERSION_CONFLICT");
      ledger.capture(uid,recordId,"assistant_proposal_discard",req.getHeader("X-Request-ID"));
      metrics.recordAssistantProposalAfterCommit("discarded");
    });
    return Map.of("success",true,"id",recordId,"version",version+1,"quality",quality,"message","已放弃方案，原行程未改变");
  }

  private Map<String,Object> pendingProposal(long uid,String id,long recordId,int version){
    owned(uid,id);
    var proposal=history.owned(uid,recordId);
    if(proposal==null)throw new ApiException(404,"助手方案不存在");
    var quality=json.readTree(proposal.get("quality_json").toString());
    if(!quality.path("assistant_confirmation_required").asBoolean(false)
        ||!"pending".equals(quality.path("assistant_proposal_status").asText(""))
        ||!id.equals(quality.path("assistant_conversation_id").asText("")))
      throw new ApiException(409,"该记录不是此会话的待确认方案");
    if(((Number)proposal.get("version")).intValue()!=version)
      throw new ApiException(409,"助手方案版本冲突","VERSION_CONFLICT");
    return proposal;
  }

  private Map<String,Object> regularTrip(long uid,long recordId){
    var record=history.owned(uid,recordId);
    if(record==null)throw new ApiException(404,"行程不存在");
    if(!json.readTree(record.get("quality_json").toString()).path("assistant_proposal_status").asText("").isBlank())
      throw new ApiException(409,"助手方案需先确认或放弃");
    return record;
  }

  private Map<String,Object> owned(long uid,String id){
    var row=conversations.owned(uid,id);
    if(row==null)throw new ApiException(404,"助手会话不存在");
    return row;
  }
  private void save(String id,long uid,String role,String content,String action,String ref){
    conversations.message(new HashMap<>(Map.of("conversation_id",id,"user_id",uid,"role",role,"content",content,"action_type",action,"action_ref",ref)));
  }
  private void saveResearch(String id,long uid,String answer,tools.jackson.databind.JsonNode data){
    tx.executeWithoutResult(status->{
    database.queryForList("SELECT id FROM users WHERE id=? FOR SHARE",uid);
    accounts.requireActive(uid);
    owned(uid,id);
    var row=new HashMap<String,Object>(Map.of("conversation_id",id,"user_id",uid,"role","assistant","content",answer,"action_type","research","action_ref",""));
    var metadata=json.createObjectNode();
    for(String field:List.of("sources","answer_status","support_check","semantic_truth_status","data_classification"))if(data.has(field))metadata.set(field,data.path(field));
    row.put("result_json",json.writeValueAsString(metadata));conversations.message(row);
    });
  }
  private ObjectNode request(Map<String,Object> row){
    var body=json.createObjectNode(); for(String f:List.of("departure_city","city","start_date","end_date","travel_days","transportation","accommodation","traveler_count","room_count","budget_total","free_text_input"))body.set(f,json.valueToTree(row.get(f)));
    body.set("preferences",json.readTree(row.get("preferences").toString())); body.set("constraints",json.readTree(row.get("plan_json").toString()).path("constraints"));
    return TripRequests.normalize(body);
  }

  private String tripContext(Map<String,Object> row){
    var summary=new StringBuilder()
        .append("目的地：").append(row.get("city"))
        .append("；日期：").append(row.get("start_date")).append(" 至 ").append(row.get("end_date"));
    try{
      var plan=json.readTree(row.get("plan_json").toString());
      for(var day:plan.path("days")){
        summary.append("\n第").append(day.path("day_index").asInt()+1).append("天：");
        var names=new ArrayList<String>();
        day.path("attractions").forEach(item->names.add(item.path("name").asText("")));
        summary.append(String.join("、",names));
      }
    }catch(Exception ignored){}
    return summary.length()>8000?summary.substring(0,8000):summary.toString();
  }
}
