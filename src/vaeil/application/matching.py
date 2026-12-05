"""Orchestrate Match proposals and bilateral acceptance in owned transactions."""
from dataclasses import dataclass, replace
from hashlib import sha256

from vaeil.application.admission import SessionPrincipal
from vaeil.domain.authentication import AccessDeniedError, AdmissionStatus, Role
from vaeil.domain.conversation import Conversation, MemberAlreadyActiveError, PairBlockedError
from vaeil.domain.matching import (
    ExplanationReviewRequiredError, Match, MatchConflictError, MatchDecision, explain_pair, rank_pairs,
)
from vaeil.domain.member import PreRevealMemberView
from vaeil.domain.repository import MemberNotFoundError


@dataclass(frozen=True, slots=True)
class MatchView:
    match_id: str
    state: str
    decision: MatchDecision | None
    partner: PreRevealMemberView
    conversation_id: str | None
    profile_summary: str | None


class MatchingApplication:
    def __init__(self, repository, *, tokens):
        self.repository, self.tokens = repository, tokens

    @staticmethod
    def _require(unit, actor, role: Role):
        principal = unit.get_principal(actor.principal_id) if isinstance(actor, SessionPrincipal) else None
        if principal is None or principal.role is not role or principal.admission is not AdmissionStatus.APPROVED:
            raise AccessDeniedError("Access is not permitted.")

    def propose_matches(self, *, actor) -> int:
        with self.repository.transaction() as unit:
            self._require(unit, actor, Role.ADMIN)
            profiles = {member.identity.member_id: member.values_profile for member in unit.list_matching_members()}
            conversations = unit.list_conversations()
            matches = unit.list_matches()
            blocked_ids = unit.list_blocked_match_ids()
            excluded = {frozenset(item.participant_ids) for item in (*conversations, *matches)}
            unavailable = {member_id for pair in conversations if pair.active for member_id in pair.participant_ids}
            unavailable.update(member_id for match in matches
                               if match.state == "pending" and match.match_id not in blocked_ids
                               for member_id in match.participant_ids)
            created = 0
            for pair in rank_pairs(profiles, excluded_pairs=excluded, unavailable_ids=unavailable):
                if unavailable.isdisjoint(pair.participant_ids):
                    unit.create_match(Match(self.tokens.new_id(), pair.participant_ids))
                    unavailable.update(pair.participant_ids)
                    created += 1
            unit.commit()
        return created

    def dating_cities(self, *, actor) -> tuple[str, ...]:
        with self.repository.transaction() as unit:
            self._require(unit, actor, Role.MEMBER)
            return unit.get_dating_cities(actor.principal_id)

    def save_dating_cities(self, *, actor, cities: tuple[str, ...]) -> None:
        with self.repository.transaction() as unit:
            self._require(unit, actor, Role.MEMBER)
            unit.save_dating_cities(actor.principal_id, cities)
            unit.commit()

    @staticmethod
    def _view(unit, match: Match, viewer_id: str) -> MatchView:
        index = match.participant_index(viewer_id)
        partner = unit.get_member(match.participant_ids[1 - index])
        blocked = match.conversation_id is not None and unit.get_conversation(match.conversation_id).blocked
        approved = None if blocked else unit.read_summary(partner.identity.member_id, "approved")
        return MatchView(match.match_id, match.state, match.decisions[index],
                         PreRevealMemberView(partner.pseudonym, partner.values_profile), match.conversation_id,
                         approved["text"] if approved else None)

    def read_matches(self, *, actor) -> tuple[MatchView, ...]:
        with self.repository.transaction() as unit:
            self._require(unit, actor, Role.MEMBER)
            blocked_ids = unit.list_blocked_match_ids()
            return tuple(self._view(unit, match, actor.principal_id)
                         for match in unit.list_member_matches(actor.principal_id)
                         if match.match_id not in blocked_ids)

    @staticmethod
    def _explanation(unit, match: Match, member_id: str) -> str:
        first, second = match.participant_ids
        partner_id = second if member_id == first else first
        return explain_pair(unit.get_member(member_id).values_profile, unit.get_member(partner_id).values_profile)

    def match_explanation(self, *, actor, match_id: str, version: str | None = None) -> tuple[str, bool, str]:
        with self.repository.transaction() as unit:
            self._require(unit, actor, Role.MEMBER)
            match = unit.get_match(match_id)
            member_id = actor.principal_id
            match.participant_index(member_id)
            if match.state != "pending" or unit.is_match_blocked(match_id):
                raise MatchConflictError("This Match is closed.")
            review = unit.read_match_explanation(match_id, member_id)
            text = self._explanation(unit, match, member_id)
            current_version = sha256(text.encode("utf-8")).hexdigest()
            if version is not None:
                if review is None or review[0] != text or version != current_version:
                    raise ExplanationReviewRequiredError("Open the current Match explanation first.")
                if not review[1]:
                    unit.acknowledge_match_explanation(match_id, member_id)
                    unit.commit()
                return text, True, current_version
            if review is None:
                unit.open_match_explanation(match_id, member_id, text)
            elif review[0] == text:
                return text, review[1], current_version
            else:
                unit.refresh_match_explanation(match_id, member_id, text)
            unit.commit()
            return text, False, current_version

    def decide_match(self, *, actor, match_id: str, decision: MatchDecision) -> MatchView:
        with self.repository.transaction() as unit:
            self._require(unit, actor, Role.MEMBER)
            previous = unit.get_match(match_id)
            previous.participant_index(actor.principal_id)
            if unit.is_match_blocked(match_id):
                raise MatchConflictError("This Match is closed.")
            match = previous.record_decision(actor.principal_id, decision)
            if match is previous:
                return self._view(unit, match, actor.principal_id)
            review = unit.read_match_explanation(match_id, actor.principal_id)
            if review is None or not review[1] or review[0] != self._explanation(unit, previous, actor.principal_id):
                raise ExplanationReviewRequiredError("Acknowledge the Match explanation before deciding.")
            if match.decisions == (MatchDecision.ACCEPT, MatchDecision.ACCEPT):
                try:
                    for member_id in match.participant_ids:
                        principal = unit.get_principal(member_id)
                        if principal is None or principal.role is not Role.MEMBER or principal.admission is not AdmissionStatus.APPROVED:
                            raise MatchConflictError("This Match cannot open a Conversation.")
                        unit.get_member(member_id)
                    if any(frozenset(item.participant_ids) == frozenset(match.participant_ids)
                           for item in unit.list_conversations()):
                        raise MatchConflictError("This Match cannot open a Conversation.")
                    conversation = Conversation(self.tokens.new_id(), match.participant_ids)
                    unit.store_conversation(conversation)
                except (MemberNotFoundError, MemberAlreadyActiveError, PairBlockedError):
                    raise MatchConflictError("This Match cannot open a Conversation.") from None
                match = replace(match, conversation_id=conversation.conversation_id)
            unit.update_match(match)
            view = self._view(unit, match, actor.principal_id)
            unit.commit()
            return view
