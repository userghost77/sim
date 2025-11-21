import json
import random
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from .models import Scenario, DecisionOption, UserScenarioLog, QuizRun

# 1. START A NEW QUIZ (Random 5)
@login_required(login_url='/')
def start_quiz(request):
    # Get all scenario IDs
    all_ids = list(Scenario.objects.values_list('id', flat=True))
    
    if len(all_ids) < 5:
        selected_ids = all_ids
    else:
        selected_ids = random.sample(all_ids, 5)
    
    id_string = ",".join(map(str, selected_ids))
    
    # Create a new Quiz Session
    run = QuizRun.objects.create(
        user=request.user,
        scenario_ids=id_string,
        current_question_index=0,
        total_score=0
    )
    
    return redirect('play_quiz_question', run_id=run.id)

# 2. PLAY CURRENT QUESTION
@login_required(login_url='/')
def play_quiz_question(request, run_id):
    run = get_object_or_404(QuizRun, id=run_id, user=request.user)
    
    if run.is_completed:
        return redirect('quiz_result', run_id=run.id)

    scenario_list = run.get_scenario_list()
    
    # Safety check for index out of bounds
    if run.current_question_index >= len(scenario_list):
        run.is_completed = True
        run.save()
        return redirect('quiz_result', run_id=run.id)

    current_scenario_id = scenario_list[run.current_question_index]
    scenario = get_object_or_404(Scenario, id=current_scenario_id)

    options_data = []
    for option in scenario.options.all():
        options_data.append({
            'id': option.id,
            'text': option.text,
            'type': option.decision_type,
            'score': option.score,
            'impact': {
                'balance': float(option.balance_impact),
                'confidence': option.confidence_delta,
                'risk': option.risk_score_delta,
                'growth_rate': float(option.future_growth_rate)
            },
            'content': {
                'why_matters': option.why_it_matters,
                'mentor': option.mentor_feedback
            }
        })

    game_config = {
        'run_id': run.id,
        'scenario_id': scenario.id,
        'question_number': run.current_question_index + 1,
        'total_questions': len(scenario_list),
        'start_balance': float(scenario.starting_balance),
        'choices': options_data
    }

    return render(request, 'scenario_play.html', {
        'scenario': scenario,
        'game_config': game_config # FIXED: Matches template variable name
    })

# 3. SUBMIT ANSWER (AJAX)
@csrf_exempt
@login_required(login_url='/')
def submit_quiz_answer(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        run_id = data.get('run_id')
        score = data.get('score')
        
        run = get_object_or_404(QuizRun, id=run_id, user=request.user)
        
        if not run.is_completed:
            run.total_score += int(score)
            run.save()
            
        return JsonResponse({'status': 'success', 'total_score': run.total_score})
    return JsonResponse({'status': 'error'}, status=400)

# 4. NEXT QUESTION LOGIC
@login_required(login_url='/')
def next_question(request, run_id):
    run = get_object_or_404(QuizRun, id=run_id, user=request.user)
    run.current_question_index += 1
    run.save()
    
    return redirect('play_quiz_question', run_id=run.id)

# 5. QUIZ RESULT PAGE
@login_required(login_url='/')
def quiz_result(request, run_id):
    run = get_object_or_404(QuizRun, id=run_id, user=request.user)
    
    percentage = (run.total_score / (len(run.get_scenario_list()) * 20)) * 100
    badge = "Financial Novice"
    badge_color = "gray"
    
    if percentage >= 80:
        badge = "Wealth Master 🏆"
        badge_color = "gold"
    elif percentage >= 50:
        badge = "Smart Saver 🥈"
        badge_color = "silver"
    elif percentage >= 30:
        badge = "Budding Investor 🥉"
        badge_color = "bronze"

    return render(request, 'quiz_result.html', {
        'run': run,
        'badge': badge,
        'badge_color': badge_color,
        'percentage': int(percentage)
    })

def home(request):
    return redirect('start_quiz')