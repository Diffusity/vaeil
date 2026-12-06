"""One SQLAlchemy Core implementation for local SQLite and deployed PostgreSQL."""
from contextlib import contextmanager
from datetime import date, datetime
import hashlib
import certifi
from sqlalchemy.engine import make_url
from sqlalchemy import LargeBinary
from vaeil.domain.authentication import (PrincipalRecord, ApplicationRecord, Role, AdmissionStatus, AdmissionDecision, AdmissionConflictError, normalize_login_email)

from sqlalchemy import UniqueConstraint, Boolean, Column, DDL, Date, ForeignKey, JSON, MetaData, String, Table, create_engine, event, delete, insert, select, update
from sqlalchemy import ForeignKeyConstraint, Integer, func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from vaeil import domain as d
from vaeil.domain import conversation as c
from vaeil.domain import messaging as m
from vaeil.domain.matching import Match, MatchDecision, MatchNotFoundError
from vaeil.domain.safety import Report, ReportDecision, ReportReason, ReportNotFoundError
from vaeil.domain.privacy import PrivateDate, PrivateText
from vaeil.domain.repository import AuditEvent, AuditKind, MemberNotFoundError, RepositoryError, StoredSession, ApplicationConflictError, InviteConflictError
from vaeil.domain.pseudonym import validate_pseudonym_candidate

metadata = MetaData()
member_preferences = Table(
    "member_preferences", metadata,
    Column("principal_id", String, ForeignKey("principals.principal_id", ondelete="CASCADE"), primary_key=True),
    Column("dating_cities", JSON, nullable=False),
)
private_photos = Table(
    "private_photos", metadata,
    Column("photo_id", String, primary_key=True),
    Column("owner_id", String, ForeignKey("principals.principal_id", ondelete="CASCADE"), nullable=False, index=True),
    Column("media_type", String, nullable=False),
    Column("content", LargeBinary, nullable=False),
)
primary_photos = Table(
    "primary_photos", metadata,
    Column("owner_id", String, ForeignKey("principals.principal_id", ondelete="CASCADE"), primary_key=True),
    Column("photo_id", String, ForeignKey("private_photos.photo_id", ondelete="CASCADE"), nullable=False),
)
photo_uploads = Table(
    "photo_uploads", metadata,
    Column("photo_id", String, primary_key=True),
    Column("owner_id", String, ForeignKey("principals.principal_id", ondelete="CASCADE"), nullable=False),
    Column("digest", String, nullable=False),
)
interview_generations = Table(
    "interview_generations", metadata,
    Column("owner_id", String, ForeignKey("principals.principal_id", ondelete="CASCADE"), primary_key=True),
    Column("generation", Integer, nullable=False),
)
profile_summaries = Table(
    "profile_summaries", metadata,
    Column("owner_id", String, ForeignKey("principals.principal_id", ondelete="CASCADE"), primary_key=True),
    Column("status", String, primary_key=True),
    Column("version", String, nullable=False), Column("text", String, nullable=False),
)
interview_turns = Table(
    "interview_turns", metadata,
    Column("owner_id", String, ForeignKey("principals.principal_id", ondelete="CASCADE"), primary_key=True),
    Column("ordinal", Integer, primary_key=True),
    Column("question", String, nullable=False),
    Column("answer", String, nullable=False),
)
interview_corrections = Table(
    "interview_corrections", metadata,
    Column("owner_id", String, primary_key=True),
    Column("ordinal", Integer, primary_key=True),
    Column("correct_turn", Integer, nullable=False),
    ForeignKeyConstraint(["owner_id", "ordinal"], ["interview_turns.owner_id", "interview_turns.ordinal"],
                         ondelete="CASCADE"),
)
matches = Table(
    "matches", metadata,
    Column("match_id", String, primary_key=True),
    Column("first_id", String, ForeignKey("members.member_id"), nullable=False),
    Column("second_id", String, ForeignKey("members.member_id"), nullable=False),
    Column("first_decision", String),
    Column("second_decision", String),
    Column("conversation_id", String, ForeignKey("conversations.conversation_id"), unique=True),
    UniqueConstraint("first_id", "second_id", name="match_unordered_pair"),
)
match_explanations = Table(
    "match_explanations", metadata,
    Column("match_id", String, ForeignKey("matches.match_id"), primary_key=True),
    Column("member_id", String, ForeignKey("members.member_id"), primary_key=True),
    Column("text", String, nullable=False),
    Column("acknowledged", Boolean, nullable=False),
)
match_blocks = Table(
    "match_blocks", metadata,
    Column("match_id", String, ForeignKey("matches.match_id"), primary_key=True),
)
members = Table(
    "members", metadata,
    Column("member_id", String, primary_key=True),
    Column("legal_name", String, nullable=False),
    Column("email", String, nullable=False),
    Column("phone", String),
    Column("date_of_birth", Date, nullable=False),
    Column("pseudonym", String, nullable=False),
    Column("normalized_pseudonym", String, nullable=False, unique=True),
    Column("profile", JSON, nullable=False),
)

conversations = Table(
    "conversations", metadata,
    Column("conversation_id", String, primary_key=True),
    Column("participant_one", String, ForeignKey("members.member_id"), nullable=False),
    Column("participant_two", String, ForeignKey("members.member_id"), nullable=False),
    Column("revealed", Boolean, nullable=False),
    Column("blocked", Boolean, nullable=False),
)

reports = Table(
    "reports", metadata,
    Column("report_id", String, primary_key=True),
    Column("conversation_id", String, ForeignKey("conversations.conversation_id"), nullable=False),
    Column("reporter_id", String, ForeignKey("members.member_id"), nullable=False),
    Column("reason", String, nullable=False),
    Column("created_at", String, nullable=False),
    Column("decision", String),
    UniqueConstraint("conversation_id", "reporter_id", name="report_conversation_reporter"),
)

match_reports = Table(
    "match_reports", metadata,
    Column("report_id", String, primary_key=True),
    Column("match_id", String, ForeignKey("matches.match_id"), nullable=False),
    Column("reporter_id", String, ForeignKey("members.member_id"), nullable=False),
    Column("reason", String, nullable=False),
    Column("created_at", String, nullable=False),
    Column("decision", String),
    UniqueConstraint("match_id", "reporter_id", name="report_match_reporter"),
)

audit_events = Table(
    "audit_events", metadata,
    Column("event_id", String, primary_key=True),
    Column("occurred_at", String, nullable=False),
    Column("actor_id", String),
    Column("subject_id", String, nullable=False),
    Column("kind", String, nullable=False),
    Column("reason_codes", JSON, nullable=False),
)
sessions = Table(
    "server_sessions", metadata,
    Column("token_digest", String, primary_key=True),
    Column("principal_id", String, nullable=False),
    Column("expires_at", String, nullable=False),
)

# Database guards are dialect DDL, not separate repository implementations.
event.listen(audit_events, "after_create", DDL(
    "CREATE TRIGGER audit_no_replace BEFORE INSERT ON audit_events "
    "WHEN EXISTS (SELECT 1 FROM audit_events WHERE event_id = NEW.event_id) "
    "BEGIN SELECT RAISE(ABORT, 'Audit event IDs cannot be replaced.'); END"
).execute_if(dialect="sqlite"))
for operation in ("UPDATE", "DELETE"):
    event.listen(audit_events, "after_create", DDL(
        f"CREATE TRIGGER audit_no_{operation.lower()} BEFORE {operation} ON audit_events "
        "BEGIN SELECT RAISE(ABORT, 'Audit events are append-only.'); END"
    ).execute_if(dialect="sqlite"))
event.listen(audit_events, "after_create", DDL(
    "CREATE FUNCTION vaeil_audit_append_only() RETURNS trigger LANGUAGE plpgsql AS $$ "
    "BEGIN RAISE EXCEPTION 'Audit events are append-only.'; END; $$"
).execute_if(dialect="postgresql"))
event.listen(audit_events, "after_create", DDL(
    "CREATE TRIGGER audit_no_mutation BEFORE UPDATE OR DELETE ON audit_events "
    "FOR EACH ROW EXECUTE FUNCTION vaeil_audit_append_only()"
).execute_if(dialect="postgresql"))
event.listen(audit_events, "after_create", DDL(
    "CREATE TRIGGER audit_no_truncate BEFORE TRUNCATE ON audit_events "
    "FOR EACH STATEMENT EXECUTE FUNCTION vaeil_audit_append_only()"
).execute_if(dialect="postgresql"))


def row_to_conversation(row) -> c.Conversation:
    return c.Conversation(row["conversation_id"], (row["participant_one"], row["participant_two"]), row["revealed"], row["blocked"])


def encode_private_value(value: PrivateText | PrivateDate) -> str | date:
    """Explicit persistence mapping only; generic private export stays forbidden."""
    if not isinstance(value, (PrivateText, PrivateDate)):
        raise TypeError("Map an opaque private scalar.")
    return value.UNWRAP_PRIVATE_VALUE_FOR_AUTHORIZED_USE()


def member_to_row(member: d.Member) -> dict:
    pseudonym = validate_pseudonym_candidate(member.identity.member_id, member.pseudonym.value, identity=member.identity)
    identity, profile = member.identity, member.values_profile
    return dict(
        member_id=identity.member_id, legal_name=encode_private_value(identity.legal_name),
        email=encode_private_value(identity.email),
        phone=None if identity.phone is None else encode_private_value(identity.phone),
        date_of_birth=encode_private_value(identity.date_of_birth), pseudonym=pseudonym.value, normalized_pseudonym=pseudonym.value.casefold(),
        profile=dict(relationship_intent=profile.relationship_intent.value, life_stage=profile.life_stage.value,
                     interests=sorted(item.value for item in profile.interests),
                     values=sorted(item.value for item in profile.values),
                     communication_style=profile.communication_style.value,
                     pace_and_lifestyle=profile.pace_and_lifestyle.value, about=profile.about),
    )


def row_to_member(row) -> d.Member:
    identity = d.MemberIdentity(row["member_id"], row["legal_name"], row["email"], row["phone"], row["date_of_birth"])
    return d.Member(identity, d.Pseudonym(row["pseudonym"]), d.build_values_profile(owner=identity, **row["profile"]))


class SqlUnitOfWork:
    def primary_photo_id(self, owner_id: str) -> str | None:
        return self._execute(select(primary_photos.c.photo_id).where(primary_photos.c.owner_id == owner_id)).scalar()

    def designate_photo(self, owner_id: str, photo_id: str) -> bool:
        owned = select(private_photos.c.photo_id).where(
            private_photos.c.owner_id == owner_id, private_photos.c.photo_id == photo_id)
        if self._execute(owned).scalar() is None:
            return False
        self._execute(delete(primary_photos).where(primary_photos.c.owner_id == owner_id))
        self._execute(insert(primary_photos).values(owner_id=owner_id, photo_id=photo_id))
        return True

    def replace_private_photo(self, owner_id: str, photo_id: str, media_type: str, content: bytes) -> bool:
        changed = self._execute(update(private_photos).where(private_photos.c.owner_id == owner_id,
            private_photos.c.photo_id == photo_id).values(media_type=media_type, content=content))
        return changed.rowcount == 1

    def remove_private_photo(self, owner_id: str, photo_id: str) -> bool:
        removed = self._execute(delete(private_photos).where(
            private_photos.c.owner_id == owner_id, private_photos.c.photo_id == photo_id))
        if removed.rowcount == 1:
            # Retain the used upload key without retaining a fingerprint of removed bytes.
            self._execute(update(photo_uploads).where(
                photo_uploads.c.owner_id == owner_id, photo_uploads.c.photo_id == photo_id).values(digest=""))
        return removed.rowcount == 1

    def list_private_photo_ids(self, owner_id: str) -> list[str]:
        photos = select(private_photos.c.photo_id).where(private_photos.c.owner_id == owner_id)
        return list(self._execute(photos.order_by(private_photos.c.photo_id)).scalars())

    def add_private_photo(self, owner_id: str, photo_id: str, media_type: str, content: bytes) -> None:
        self._execute(insert(private_photos).values(owner_id=owner_id, photo_id=photo_id,
                                                    media_type=media_type, content=content))

    def record_photo_upload(self, owner_id: str, photo_id: str, digest: str) -> None:
        self._execute(insert(photo_uploads).values(owner_id=owner_id, photo_id=photo_id, digest=digest))

    def photo_upload_digest(self, owner_id: str, photo_id: str) -> str | None:
        return self._execute(select(photo_uploads.c.digest).where(
            photo_uploads.c.owner_id == owner_id, photo_uploads.c.photo_id == photo_id)).scalar()

    def read_private_photo(self, owner_id: str, photo_id: str) -> tuple[str, bytes] | None:
        photo = self._execute(select(private_photos.c.media_type, private_photos.c.content).where(
            private_photos.c.owner_id == owner_id, private_photos.c.photo_id == photo_id,
        )).first()
        if photo is None:
            return None
        return photo.media_type, photo.content

    def __init__(self, connection):
        self._connection = connection
        self._failed = False
        self._committed = False

    def interview_turns(self, owner_id):
        statement = select(interview_turns.c.question, interview_turns.c.answer).where(
            interview_turns.c.owner_id == owner_id
        ).order_by(interview_turns.c.ordinal)
        turns = [dict(row) for row in self._execute(statement).mappings()]
        for ordinal, target in self._execute(select(interview_corrections.c.ordinal, interview_corrections.c.correct_turn)
                                             .where(interview_corrections.c.owner_id == owner_id)):
            turns[ordinal]["correct_turn"] = target
        return turns

    def read_summary(self, owner_id, status):
        row = self._execute(select(profile_summaries.c.version, profile_summaries.c.text).where(
            profile_summaries.c.owner_id == owner_id, profile_summaries.c.status == status)).mappings().first()
        return dict(row) if row is not None else None

    def replace_summary(self, owner_id, status, summary):
        self._execute(delete(profile_summaries).where(
            profile_summaries.c.owner_id == owner_id, profile_summaries.c.status == status))
        if summary is not None:
            self._execute(insert(profile_summaries).values(owner_id=owner_id, status=status, **summary))

    def add_interview_turn(self, owner_id, ordinal, question, answer, *, correct_turn=None):
        self._execute(insert(interview_turns).values(
            owner_id=owner_id, ordinal=ordinal, question=question, answer=answer,
        ))
        if correct_turn is not None:
            self._execute(insert(interview_corrections).values(owner_id=owner_id, ordinal=ordinal, correct_turn=correct_turn))

    def interview_generation(self, owner_id: str) -> int:
        return self._execute(select(interview_generations.c.generation).where(
            interview_generations.c.owner_id == owner_id)).scalar_one_or_none() or 0

    def delete_interview_turns(self, owner_id: str, generation: int) -> None:
        self._execute(delete(interview_turns).where(interview_turns.c.owner_id == owner_id))
        if generation == 0:
            self._execute(insert(interview_generations).values(owner_id=owner_id, generation=1))
        else:
            self._execute(update(interview_generations).where(interview_generations.c.owner_id == owner_id)
                          .values(generation=generation + 1))

    def add_member(self, member: d.Member) -> None:
        if self._execute(select(members.c.member_id).where(members.c.member_id == member.identity.member_id)).first():
            raise d.PseudonymAlreadySetError("Pseudonym is fixed once set.")
        self._execute(insert(members).values(**member_to_row(member)))

    def get_member(self, member_id: str) -> d.Member:
        row = self._execute(select(members).where(members.c.member_id == member_id)).mappings().first()
        if row is None:
            raise MemberNotFoundError("Member not found.")
        return row_to_member(row)

    def list_matching_members(self) -> tuple[d.Member, ...]:
        photo_count = select(func.count(private_photos.c.photo_id)).where(
            private_photos.c.owner_id == members.c.member_id,
        ).scalar_subquery()
        approved_summary = select(profile_summaries.c.owner_id).where(
            profile_summaries.c.owner_id == members.c.member_id,
            profile_summaries.c.status == "approved",
        ).exists()
        rows = self._execute(select(members).join(
            principals, principals.c.principal_id == members.c.member_id
        ).where(principals.c.role == Role.MEMBER.value,
                principals.c.admission == AdmissionStatus.APPROVED.value,
                photo_count >= 6, approved_summary)).mappings()
        return tuple(row_to_member(row) for row in rows)

    def get_dating_cities(self, principal_id: str) -> tuple[str, ...]:
        owner = member_preferences.c.principal_id == principal_id
        cities = self._execute(select(member_preferences.c.dating_cities).where(owner)).scalar_one_or_none()
        return tuple(cities or ())

    def save_dating_cities(self, principal_id: str, cities: tuple[str, ...]) -> None:
        owner = member_preferences.c.principal_id == principal_id
        changed = self._execute(update(member_preferences).where(owner).values(dating_cities=list(cities)))
        if not changed.rowcount:
            self._execute(insert(member_preferences).values(principal_id=principal_id, dating_cities=list(cities)))

    def list_conversations(self) -> tuple[c.Conversation, ...]:
        return tuple(row_to_conversation(row) for row in self._execute(select(conversations)).mappings())

    def list_matches(self) -> tuple[Match, ...]:
        return tuple(self._read_matches(select(matches)))

    def list_member_matches(self, member_id: str) -> tuple[Match, ...]:
        statement = select(matches).where((matches.c.first_id == member_id) | (matches.c.second_id == member_id))
        return tuple(self._read_matches(statement))

    def get_match(self, match_id: str) -> Match:
        match = next(self._read_matches(select(matches).where(matches.c.match_id == match_id)), None)
        if match is None:
            raise MatchNotFoundError("Match not found.")
        return match

    def is_match_blocked(self, match_id: str) -> bool:
        return self._execute(select(match_blocks.c.match_id).where(match_blocks.c.match_id == match_id)).first() is not None

    def read_match_explanation(self, match_id: str, member_id: str) -> tuple[str, bool] | None:
        row = self._execute(select(match_explanations.c.text, match_explanations.c.acknowledged).where(
            match_explanations.c.match_id == match_id, match_explanations.c.member_id == member_id)).first()
        return (row.text, row.acknowledged) if row is not None else None

    def open_match_explanation(self, match_id: str, member_id: str, text: str) -> None:
        self._execute(insert(match_explanations).values(
            match_id=match_id, member_id=member_id, text=text, acknowledged=False))

    def refresh_match_explanation(self, match_id: str, member_id: str, text: str) -> None:
        self._execute(update(match_explanations).where(
            match_explanations.c.match_id == match_id, match_explanations.c.member_id == member_id
        ).values(text=text, acknowledged=False))

    def acknowledge_match_explanation(self, match_id: str, member_id: str) -> None:
        self._execute(update(match_explanations).where(
            match_explanations.c.match_id == match_id, match_explanations.c.member_id == member_id
        ).values(acknowledged=True))

    def list_blocked_match_ids(self) -> frozenset[str]:
        return frozenset(self._execute(select(match_blocks.c.match_id)).scalars())

    def block_match(self, match_id: str) -> None:
        self._execute(insert(match_blocks).values(match_id=match_id))

    def _read_matches(self, statement):
        for row in self._execute(statement.order_by(matches.c.match_id)).mappings():
            yield Match(row["match_id"], (row["first_id"], row["second_id"]),
                        tuple(None if value is None else MatchDecision(value)
                              for value in (row["first_decision"], row["second_decision"])),
                        row["conversation_id"])

    def create_match(self, match: Match) -> None:
        first, second = match.participant_ids
        self._execute(insert(matches).values(match_id=match.match_id, first_id=first, second_id=second))

    def update_match(self, match: Match) -> None:
        first, second = match.decisions
        self._execute(update(matches).where(matches.c.match_id == match.match_id).values(
            first_decision=None if first is None else first.value,
            second_decision=None if second is None else second.value,
            conversation_id=match.conversation_id))

    def store_conversation(self, conversation: c.Conversation) -> None:
        existing = tuple(row_to_conversation(row) for row in self._execute(select(conversations)).mappings())
        c.validate_conversation_storage(conversation, existing)
        values = dict(conversation_id=conversation.conversation_id,
                      participant_one=conversation.participant_ids[0], participant_two=conversation.participant_ids[1],
                      revealed=conversation.revealed, blocked=conversation.blocked)
        previous = any(item.conversation_id == conversation.conversation_id for item in existing)
        statement = update(conversations).where(conversations.c.conversation_id == conversation.conversation_id) if previous else insert(conversations)
        self._execute(statement.values(**values))

    def get_conversation(self, conversation_id: str) -> c.Conversation:
        row = self._execute(select(conversations).where(conversations.c.conversation_id == conversation_id)).mappings().first()
        if row is None:
            raise c.ConversationNotFoundError("Conversation not found.")
        return row_to_conversation(row)

    def add_principal(self, principal: PrincipalRecord) -> None:
        if not isinstance(principal, PrincipalRecord):
            raise TypeError("Store a typed principal.")
        identity = principal.identity
        self._execute(insert(principals).values(
            principal_id=identity.member_id, legal_name=encode_private_value(identity.legal_name),
            email=encode_private_value(identity.email), phone=None if identity.phone is None else encode_private_value(identity.phone),
            date_of_birth=encode_private_value(identity.date_of_birth),
            login_email=normalize_login_email(encode_private_value(principal.login_email)),
            password_hash=encode_private_value(principal.password_hash), role=principal.role.value,
            admission=principal.admission.value))

    def get_principal(self, principal_id: str) -> PrincipalRecord | None:
        row = self._execute(select(principals).where(principals.c.principal_id == principal_id)).mappings().first()
        return None if row is None else row_to_principal(row)

    def get_principal_by_email(self, email: str) -> PrincipalRecord | None:
        row = self._execute(select(principals).where(principals.c.login_email == normalize_login_email(email))).mappings().first()
        return None if row is None else row_to_principal(row)

    def add_application(self, application: ApplicationRecord) -> None:
        if not isinstance(application, ApplicationRecord):
            raise TypeError("Store a typed application.")
        self.add_principal(application.principal)
        self._execute(insert(applications).values(principal_id=application.principal.identity.member_id, note=application.note))

    def get_application(self, principal_id: str) -> ApplicationRecord | None:
        principal = self.get_principal(principal_id)
        row = self._execute(select(applications.c.note).where(applications.c.principal_id == principal_id)).first()
        return None if principal is None or row is None else ApplicationRecord(principal, row[0])

    def list_pending_applications(self) -> tuple[ApplicationRecord, ...]:
        ids = self._execute(select(principals.c.principal_id).join(applications).where(
            principals.c.admission == AdmissionStatus.NEEDS_REVIEW.value).order_by(principals.c.principal_id)).scalars()
        return tuple(self.get_application(identifier) for identifier in ids)

    def issue_invite(self, code: str, *, issuer_id: str) -> None:
        if not isinstance(code, str) or not code.strip():
            raise d.InvalidInviteError("Invite is invalid.")
        self._execute(insert(invites).values(code_digest=hashlib.sha256(code.encode()).hexdigest(), issuer_id=issuer_id))

    def require_invite(self, code: str) -> None:
        if not isinstance(code, str):
            raise d.InvalidInviteError("Invite is invalid.")
        key = hashlib.sha256(code.encode()).hexdigest()
        row = self._execute(select(invites.c.redeemed_by).where(invites.c.code_digest == key)).first()
        if row is None:
            raise d.InvalidInviteError("Invite is invalid.")
        if row[0] is not None:
            raise d.InviteAlreadyRedeemedError("Invite is already redeemed.")

    def consume_invite(self, code: str, *, principal_id: str) -> None:
        self.require_invite(code)
        key = hashlib.sha256(code.encode()).hexdigest()
        result = self._execute(update(invites).where(invites.c.code_digest == key, invites.c.redeemed_by.is_(None))
                               .values(redeemed_by=principal_id))
        if result.rowcount != 1:
            raise d.InviteAlreadyRedeemedError("Invite is already redeemed.")

    def set_admission_decision(self, principal_id: str, decision: AdmissionDecision) -> None:
        if not isinstance(decision, AdmissionDecision):
            raise TypeError("Use a human admission decision.")
        approved = decision is AdmissionDecision.APPROVE
        result = self._execute(update(principals).where(principals.c.principal_id == principal_id,
                               principals.c.admission == AdmissionStatus.NEEDS_REVIEW.value,
                               principals.c.role == Role.APPLICANT.value).values(
                                   admission=AdmissionStatus.APPROVED.value if approved else AdmissionStatus.REJECTED.value,
                                   role=Role.MEMBER.value if approved else Role.APPLICANT.value))
        if result.rowcount != 1:
            raise AdmissionConflictError("Application is missing or already decided.")

    def save_onboarding_draft(self, principal_id, draft):
        from vaeil.domain.profile import build_profile_draft, profile_draft_payload
        principal = self.get_principal(principal_id)
        if principal is None:
            raise MemberNotFoundError("Member not found.")
        normalized = build_profile_draft(draft, owner=principal.identity)
        exists = self._execute(select(onboarding.c.principal_id).where(onboarding.c.principal_id == principal_id)).first()
        statement = update(onboarding).where(onboarding.c.principal_id == principal_id) if exists else insert(onboarding)
        self._execute(statement.values(principal_id=principal_id, draft=profile_draft_payload(normalized)))

    def get_onboarding_draft(self, principal_id):
        from vaeil.domain.profile import ProfileDraftInput, build_profile_draft
        principal = self.get_principal(principal_id)
        if principal is None:
            raise MemberNotFoundError("Member not found.")
        row = self._execute(select(onboarding.c.draft).where(onboarding.c.principal_id == principal_id)).first()
        return build_profile_draft(ProfileDraftInput(**({} if row is None else row[0])), owner=principal.identity)

    def update_values_profile(self, member_id, profile):
        previous = self.get_member(member_id)
        member = d.Member(previous.identity, previous.pseudonym, profile)
        self._execute(update(members).where(members.c.member_id == member_id).values(profile=member_to_row(member)["profile"]))

    @staticmethod
    def _report_from_row(row) -> Report:
        decision = None if row["decision"] is None else ReportDecision(row["decision"])
        return Report(row["report_id"], row.get("conversation_id"), row["reporter_id"], ReportReason(row["reason"]),
                      datetime.fromisoformat(row["created_at"]), decision, row.get("match_id"))

    def find_report(self, conversation_id, reporter_id):
        row = self._execute(select(reports).where(reports.c.conversation_id == conversation_id,
                                                   reports.c.reporter_id == reporter_id)).mappings().one_or_none()
        return None if row is None else self._report_from_row(row)

    def find_match_report(self, match_id, reporter_id):
        row = self._execute(select(match_reports).where(match_reports.c.match_id == match_id,
            match_reports.c.reporter_id == reporter_id)).mappings().one_or_none()
        return None if row is None else self._report_from_row(row)

    def add_report(self, report: Report):
        table, subject = ((match_reports, {"match_id": report.match_id}) if report.match_id is not None
                          else (reports, {"conversation_id": report.conversation_id}))
        self._execute(insert(table).values(**subject, report_id=report.report_id, reporter_id=report.reporter_id,
            reason=report.reason.value, created_at=report.created_at.isoformat()))

    @staticmethod
    def _report_table(report_id):
        return match_reports if report_id.startswith("proposal-") else reports

    def get_report(self, report_id: str) -> Report:
        table = self._report_table(report_id)
        row = self._execute(select(table).where(table.c.report_id == report_id)).mappings().one_or_none()
        if row is None:
            raise ReportNotFoundError("Report not found.")
        return self._report_from_row(row)

    def list_pending_reports(self):
        pending = []
        for table in (reports, match_reports):
            rows = self._execute(select(table).where(table.c.decision.is_(None))).mappings()
            pending.extend(self._report_from_row(row) for row in rows)
        return tuple(sorted(pending, key=lambda report: (report.created_at, report.report_id)))

    def set_report_decision(self, report_id: str, decision: ReportDecision):
        table = self._report_table(report_id)
        self._execute(update(table).where(table.c.report_id == report_id).values(decision=decision.value))

    def append_audit(self, event: AuditEvent) -> None:
        if not isinstance(event, AuditEvent):
            raise TypeError("Append a typed audit event.")
        self._execute(insert(audit_events).values(
            event_id=event.event_id, occurred_at=event.occurred_at.isoformat(), actor_id=event.actor_id,
            subject_id=event.subject_id, kind=event.kind.value,
            reason_codes=[reason.value for reason in event.reason_codes],
        ))

    def list_audit(self, *, subject_id: str) -> tuple[AuditEvent, ...]:
        rows = self._execute(select(audit_events).where(audit_events.c.subject_id == subject_id)
                                       .order_by(audit_events.c.occurred_at, audit_events.c.event_id)).mappings()
        return tuple(AuditEvent(row["event_id"], datetime.fromisoformat(row["occurred_at"]), row["actor_id"],
                                row["subject_id"], AuditKind(row["kind"]),
                                tuple(d.IdentifierReason(reason) for reason in row["reason_codes"])) for row in rows)

    def put_session(self, session: StoredSession) -> None:
        if not isinstance(session, StoredSession):
            raise TypeError("Store a typed server session.")
        digest = encode_private_value(session.token_digest)
        values = dict(token_digest=digest, principal_id=session.principal_id, expires_at=session.expires_at.isoformat())
        result = self._execute(update(sessions).where(sessions.c.token_digest == digest).values(**values))
        if result.rowcount == 0:
            self._execute(insert(sessions).values(**values))

    def get_session(self, token_digest: str) -> StoredSession | None:
        row = self._execute(select(sessions).where(sessions.c.token_digest == token_digest)).mappings().first()
        return None if row is None else StoredSession(row["token_digest"], row["principal_id"], datetime.fromisoformat(row["expires_at"]))

    def delete_session(self, token_digest: str) -> None:
        self._execute(delete(sessions).where(sessions.c.token_digest == token_digest))

    def _execute(self, statement):
        if self._failed or self._committed:
            raise RepositoryError("The transaction is no longer usable.")
        try:
            return self._connection.execute(statement)
        except SQLAlchemyError as error:
            self._failed = True
            original = getattr(error, "orig", None)
            constraint = getattr(getattr(original, "diag", None), "constraint_name", "") or ""
            if isinstance(error, IntegrityError) and (
                "normalized_pseudonym" in constraint or "members.normalized_pseudonym" in str(original)
            ):
                raise d.PseudonymTakenError("Pseudonym is already taken.") from None
            if isinstance(error, IntegrityError) and (
                constraint in {"principals_login_email_key", "principals_pkey"}
                or "principals.login_email" in str(original) or "principals.principal_id" in str(original)
            ):
                raise ApplicationConflictError("Application conflicts with an existing account.") from None
            if isinstance(error, IntegrityError) and (
                constraint in {'message_request_owner', 'review_digest_owner', 'messages_pkey'}
                or 'messages.' in str(original) or 'message_review_claims.' in str(original)
            ):
                raise m.MessageConflictError('Message conflicts with an existing request or review.') from None
            if isinstance(error, IntegrityError) and (
                constraint == "invites_pkey" or "invites.code_digest" in str(original)
            ):
                raise InviteConflictError("Invite issuance conflicts with an existing Invite.") from None
            raise RepositoryError("Repository operation failed.") from None

    def commit(self) -> None:
        if self._failed or self._committed:
            raise RepositoryError("The transaction cannot be committed.")
        try:
            self._connection.commit()
            self._committed = True
        except SQLAlchemyError:
            self._failed = True
            raise RepositoryError("Repository commit failed.") from None


    def find_message_by_request(self, conversation_id, sender_id, request_id):
        row = self._execute(select(messages).where(messages.c.conversation_id == conversation_id,
            messages.c.sender_id == sender_id, messages.c.request_id == m.message_request_key(request_id))).mappings().first()
        return None if row is None else row_to_message(row)

    def get_message(self, message_id):
        row = self._execute(select(messages).where(messages.c.message_id == message_id)).mappings().first()
        if row is None:
            raise m.MessageNotFoundError('Message not found.')
        return row_to_message(row)

    def review_text_exists(self, conversation_id, sender_id, digest):
        return self._execute(select(message_review_claims.c.message_id).where(
            message_review_claims.c.conversation_id == conversation_id,
            message_review_claims.c.sender_id == sender_id, message_review_claims.c.text_digest == digest)).first() is not None

    def _reserve_message_review(self, message):
        row = self._execute(select(message_review_claims.c.message_id).where(
            message_review_claims.c.conversation_id == message.conversation_id,
            message_review_claims.c.sender_id == message.sender_id,
            message_review_claims.c.text_digest == message.text_digest)).first()
        if row is not None:
            if row[0] != message.message_id:
                raise m.MessageConflictError('This Message text already has a review decision.')
            return
        self._execute(insert(message_review_claims).values(conversation_id=message.conversation_id,
            sender_id=message.sender_id, text_digest=message.text_digest, message_id=message.message_id))

    def add_message(self, message, *, processing=False):
        if not isinstance(message, m.MessageRecord):
            raise m.MessageShapeError('Use a typed Message record.')
        if self.review_text_exists(message.conversation_id, message.sender_id, message.text_digest):
            raise m.MessageConflictError('This Message text already has a review decision.')
        self._execute(insert(messages).values(**message_to_row(message), processing=processing))
        if message.review_state is m.ReviewState.PENDING:
            self._reserve_message_review(message)

    def message_is_processing(self, message_id):
        row = self._execute(select(messages.c.processing).where(messages.c.message_id == message_id)).first()
        return row is not None and row[0]

    def finish_message(self, message):
        previous = self.get_message(message.message_id)
        if not self.message_is_processing(message.message_id) or any(
                getattr(previous, key) != getattr(message, key) for key in ('conversation_id', 'sender_id', 'text', 'request_id', 'created_at')):
            raise m.MessageConflictError('Message processing is no longer available.')
        if message.review_state is m.ReviewState.PENDING:
            self._reserve_message_review(message)
        self._execute(update(messages).where(messages.c.message_id == message.message_id).values(**message_to_row(message), processing=False))

    def update_message(self, message):
        if self.message_is_processing(message.message_id):
            raise m.MessageConflictError('Message is still being checked.')
        previous = self.get_message(message.message_id)
        immutable = ('conversation_id', 'sender_id', 'text', 'request_id', 'created_at')
        if any(getattr(previous, key) != getattr(message, key) for key in immutable):
            raise m.MessageConflictError('Message ownership and body are fixed.')
        if previous == message:
            return
        allowed = (previous.review_state is m.ReviewState.NOT_SUBMITTED and previous.assessment.outcome is m.MessageOutcome.WITHHELD
                   and message.review_state is m.ReviewState.PENDING) or (
                   previous.review_state is m.ReviewState.PENDING and message.review_state in {m.ReviewState.RELEASED, m.ReviewState.DISCARDED})
        if not allowed:
            raise m.MessageConflictError('Message review transition is not available.')
        if message.review_state is not m.ReviewState.NOT_SUBMITTED:
            self._reserve_message_review(message)
        self._execute(update(messages).where(messages.c.message_id == message.message_id).values(**message_to_row(message)))

    def list_delivered_messages(self, conversation_id, *, limit=None, before=None):
        delivered = select(messages).where(messages.c.conversation_id == conversation_id,
                                           messages.c.outcome != m.MessageOutcome.WITHHELD.value)
        if before is not None:
            anchor = self._execute(delivered.with_only_columns(messages.c.delivered_at)
                                   .where(messages.c.message_id == before)).scalar_one_or_none()
            if anchor is None:
                raise m.MessageNotFoundError("Message not found.")
            delivered = delivered.where((messages.c.delivered_at < anchor) |
                                        ((messages.c.delivered_at == anchor) & (messages.c.message_id < before)))
        newest_first = delivered.order_by(messages.c.delivered_at.desc(), messages.c.message_id.desc())
        rows = self._execute(newest_first.limit(limit)).mappings()
        return tuple(reversed([row_to_message(row) for row in rows]))

    def list_sender_messages(self, conversation_id, sender_id):
        rows = self._execute(select(messages).where(messages.c.conversation_id == conversation_id,
            messages.c.sender_id == sender_id).order_by(messages.c.created_at, messages.c.message_id)).mappings()
        return tuple(row_to_message(row) for row in rows)

    def list_review_message_ids(self):
        return tuple(row[0] for row in self._execute(select(messages.c.message_id).where(
            (messages.c.review_state == m.ReviewState.PENDING.value) | (
                (messages.c.outcome == m.MessageOutcome.ESCALATED.value)
                & ~select(escalation_decisions.c.message_id).where(
                    escalation_decisions.c.message_id == messages.c.message_id).exists()
            )
            ).order_by(messages.c.created_at, messages.c.message_id)))


    def get_escalation_decision(self, message_id: str):
        value = self._execute(select(escalation_decisions.c.decision).where(
            escalation_decisions.c.message_id == message_id)).scalar_one_or_none()
        return None if value is None else m.EscalationDecision(value)

    def store_escalation_decision(self, message_id: str, decision: m.EscalationDecision):
        self._execute(insert(escalation_decisions).values(message_id=message_id, decision=decision.value))

    def get_reveal_consents(self, conversation_id):
        from vaeil.domain.reveal import RevealConsents
        self.get_conversation(conversation_id)
        ids = self._execute(select(reveal_consents.c.member_id).where(
            reveal_consents.c.conversation_id == conversation_id)).scalars()
        return RevealConsents(conversation_id, frozenset(ids))

    def store_reveal_consents(self, consents):
        from vaeil.domain.reveal import RevealConsents, RevealEvidenceError
        if not isinstance(consents, RevealConsents):
            raise RevealEvidenceError('Store validated Conversation consent.')
        conversation = self.get_conversation(consents.conversation_id)
        if (not isinstance(consents.consented_member_ids, frozenset)
            or not consents.consented_member_ids.issubset(conversation.participant_ids)):
            raise RevealEvidenceError('Store consent only for this participant pair.')
        self._execute(delete(reveal_consents).where(reveal_consents.c.conversation_id == consents.conversation_id))
        for member_id in sorted(consents.consented_member_ids):
            self._execute(insert(reveal_consents).values(conversation_id=consents.conversation_id, member_id=member_id))


class SqlRepository:
    def __init__(self, engine):
        self._engine = engine

    @contextmanager
    def transaction(self):
        try:
            with self._engine.connect() as connection:
                try:
                    if connection.dialect.name == "postgresql":
                        # Database-scoped transaction lock, shared across app processes.
                        # The small demo serializes repository transactions rather than
                        # risking check/insert races for multi-row Conversation rules.
                        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(843590001)")
                    yield SqlUnitOfWork(connection)
                finally:
                    connection.rollback()
        except SQLAlchemyError:
            raise RepositoryError("Repository operation failed.") from None


@contextmanager
def open_repository(url: str = "sqlite:///vaeil.sqlite"):
    engine = None
    try:
        if url.startswith(("postgresql://", "postgres://")):
            url = "postgresql+psycopg://" + url.split("://", 1)[1]
        try:
            parsed_url = make_url(url)
            connect_args = {}
            if parsed_url.drivername.startswith("postgresql") and parsed_url.host not in {"127.0.0.1", "localhost", "::1"}:
                connect_args = {"sslmode": "verify-full", "sslrootcert": certifi.where(), "connect_timeout": 2,
                                "options": "-c statement_timeout=2000 -c lock_timeout=2000"}
            engine = create_engine(url, echo=False, hide_parameters=True, connect_args=connect_args)
        except (SQLAlchemyError, ValueError, TypeError):
            raise RepositoryError("Repository configuration is invalid.") from None
        if engine.dialect.name == "sqlite":
            @event.listens_for(engine, "connect")
            def configure_sqlite(connection, _):
                connection.isolation_level = None
                connection.execute("PRAGMA foreign_keys=ON")

            @event.listens_for(engine, "begin")
            def begin_sqlite(connection):
                connection.exec_driver_sql("BEGIN IMMEDIATE")
        metadata.create_all(engine)
        yield SqlRepository(engine)
    except SQLAlchemyError:
        raise RepositoryError("Repository unavailable.") from None
    finally:
        if engine is not None:
            engine.dispose()



principals = Table(
    "principals", metadata,
    Column("principal_id", String, primary_key=True),
    Column("legal_name", String, nullable=False), Column("email", String, nullable=False),
    Column("phone", String), Column("date_of_birth", Date, nullable=False),
    Column("login_email", String, nullable=False, unique=True), Column("password_hash", String, nullable=False),
    Column("role", String, nullable=False), Column("admission", String, nullable=False),
)
applications = Table(
    "applications", metadata, Column("principal_id", String, ForeignKey("principals.principal_id"), primary_key=True),
    Column("note", String, nullable=False),
)
invites = Table(
    "invites", metadata, Column("code_digest", String, primary_key=True),
    Column("issuer_id", String, nullable=False), Column("redeemed_by", String),
)


def row_to_principal(row) -> PrincipalRecord:
    identity = d.MemberIdentity(row["principal_id"], row["legal_name"], row["email"], row["phone"], row["date_of_birth"])
    return PrincipalRecord(identity, PrivateText(row["login_email"]), PrivateText(row["password_hash"]),
                           Role(row["role"]), AdmissionStatus(row["admission"]))


onboarding = Table(
    "onboarding_drafts", metadata,
    Column("principal_id", String, ForeignKey("principals.principal_id"), primary_key=True),
    Column("draft", JSON, nullable=False),
)


messages = Table(
    'messages', metadata, Column('message_id', String, primary_key=True),
    Column('conversation_id', String, ForeignKey('conversations.conversation_id'), nullable=False),
    Column('sender_id', String, ForeignKey('members.member_id'), nullable=False),
    Column('text', String, nullable=False), Column('request_id', String, nullable=False),
    Column('text_digest', String, nullable=False), Column('processing', Boolean, nullable=False), Column('outcome', String, nullable=False),
    Column('reason', String), Column('identifier_reasons', JSON, nullable=False),
    Column('review_state', String, nullable=False), Column('provenance', String, nullable=False),
    Column('created_at', String, nullable=False), Column('delivered_at', String),
    UniqueConstraint('conversation_id', 'sender_id', 'request_id', name='message_request_owner'),
)
escalation_decisions = Table(
    "escalation_decisions", metadata,
    Column("message_id", String, ForeignKey("messages.message_id"), primary_key=True),
    Column("decision", String, nullable=False),
)
message_review_claims = Table(
    'message_review_claims', metadata,
    Column('conversation_id', String, ForeignKey('conversations.conversation_id'), nullable=False),
    Column('sender_id', String, ForeignKey('members.member_id'), nullable=False),
    Column('text_digest', String, nullable=False),
    Column('message_id', String, ForeignKey('messages.message_id'), nullable=False),
    UniqueConstraint('conversation_id', 'sender_id', 'text_digest', name='review_digest_owner'),
)


def message_to_row(message):
    assessment = message.assessment
    return dict(message_id=message.message_id, conversation_id=message.conversation_id,
        sender_id=message.sender_id, text=message.text, request_id=message.request_id,
        text_digest=message.text_digest, outcome=assessment.outcome.value,
        reason=None if assessment.reason is None else assessment.reason.value,
        identifier_reasons=[reason.value for reason in assessment.identifier_reasons],
        review_state=message.review_state.value, provenance=message.provenance.value,
        created_at=message.created_at.isoformat(), delivered_at=None if message.delivered_at is None else message.delivered_at.isoformat())


def row_to_message(row):
    reason = None if row['reason'] is None else (m.ReviewReason.REQUIRED if row['reason'] == m.ReviewReason.REQUIRED.value else m.ModerationFailure(row['reason']))
    assessment = m.MessageAssessment(m.MessageOutcome(row['outcome']), tuple(d.IdentifierReason(code) for code in row['identifier_reasons']), reason)
    return m.MessageRecord(row['message_id'], row['conversation_id'], row['sender_id'], row['text'], row['request_id'],
        assessment, datetime.fromisoformat(row['created_at']),
        delivered_at=None if row['delivered_at'] is None else datetime.fromisoformat(row['delivered_at']),
        review_state=m.ReviewState(row['review_state']), provenance=m.MessageProvenance(row['provenance']))


reveal_consents = Table(
    "reveal_consents", metadata,
    Column("conversation_id", String, ForeignKey("conversations.conversation_id"), primary_key=True),
    Column("member_id", String, ForeignKey("members.member_id"), primary_key=True),
)
