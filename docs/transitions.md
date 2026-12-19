# Модель состояний заявки на усыновление

Диаграмма состояний: `state-diagram.png`. BPMN-диаграмма: `bpmn.png`.

## Состояния

| Код | Название | Описание |
|---|---|---|
| registered | Зарегистрирована | Заявка подана кандидатом и зарегистрирована системой (начальное). |
| form_review | На проверке анкеты | Куратор проверяет полноту и корректность анкеты кандидата. |
| clarification | На уточнении | Кандидату отправлен запрос на уточнение анкеты, ожидается доработка. |
| checks_in_progress | Идут проверки | Волонтёр проводит визит к кандидату, ветеринар готовит заключение (параллельно). |
| results_review | Рассмотрение результатов | Обе проверки завершены, куратор рассматривает их результаты. |
| approved | Одобрено | Результаты проверок положительные, заявка одобрена. |
| contract_prepared | Договор подготовлен | Куратор подготовил договор усыновления. |
| invitation_sent | Приглашение отправлено | Кандидату отправлено приглашение на подписание договора, ожидается ответ. |
| contract_signed | Договор подписан | Кандидат подписал договор усыновления. |
| adopted | Животное передано | Куратор оформил передачу животного кандидату (конечное, успех). |
| rejected | Отклонена | Заявка отклонена по результатам проверок (конечное, отказ). |
| withdrawn | Отозвана | Кандидат отозвал заявку (конечное, отмена). |
| expired | Закрыта по сроку | Кандидат не ответил в установленный срок (конечное, закрытие по сроку). |

Параллельные ветви BPMN отражены полями сущности `visit_result` (результат визита волонтёра) и
`vet_result` (ветеринарное заключение) со значениями `passed` / `failed`; статус меняется на
`results_review`, когда заполнены оба поля.

## Таблица переходов

| Текущее состояние | Действие | Роль | Условие перехода | Новое состояние |
|---|---|---|---|---|
| registered | send_to_review | system | — | form_review |
| form_review | accept_form | curator | — | checks_in_progress |
| form_review | request_clarification | curator | — | clarification |
| clarification | resubmit | candidate | — | form_review |
| clarification | expire | system | срок 7 дней истёк | expired |
| checks_in_progress | complete_visit | volunteer | vet_result не заполнен | checks_in_progress |
| checks_in_progress | complete_visit | volunteer | vet_result заполнен | results_review |
| checks_in_progress | complete_vet_check | veterinarian | visit_result не заполнен | checks_in_progress |
| checks_in_progress | complete_vet_check | veterinarian | visit_result заполнен | results_review |
| results_review | approve | curator | visit_result = passed и vet_result = passed | approved |
| results_review | reject | curator | visit_result = failed или vet_result = failed | rejected |
| approved | prepare_contract | curator | — | contract_prepared |
| contract_prepared | send_invitation | system | — | invitation_sent |
| invitation_sent | sign_contract | candidate | — | contract_signed |
| invitation_sent | expire | system | срок 14 дней истёк | expired |
| contract_signed | hand_over | curator | — | adopted |
| registered, form_review, clarification, checks_in_progress, results_review, approved, contract_prepared, invitation_sent | withdraw | candidate | — | withdrawn |

Возврат на доработку: `form_review` → `clarification` (request_clarification) → `form_review` (resubmit).
Из конечных состояний (adopted, rejected, withdrawn, expired) переходов нет.
