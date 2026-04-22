(define (domain nondurative-logistics-test)
  (:requirements :strips :typing)

  (:types
    location truck package
  )

  (:predicates
    (truck-location ?t - truck ?loc - location)
    (package-location ?p - package ?loc - location)
    (in-truck ?p - package ?t - truck)
    (connected ?from - location ?to - location)
  )

  (:action pickup
    :parameters (?p - package ?t - truck ?loc - location)
    :precondition (and
      (truck-location ?t ?loc)
      (package-location ?p ?loc)
    )
    :effect (and
      (not (package-location ?p ?loc))
      (in-truck ?p ?t)
    )
  )

  (:action move
    :parameters (?t - truck ?from - location ?to - location)
    :precondition (and
      (truck-location ?t ?from)
      (connected ?from ?to)
    )
    :effect (and
      (not (truck-location ?t ?from))
      (truck-location ?t ?to)
    )
  )

  (:action drop
    :parameters (?p - package ?t - truck ?loc - location)
    :precondition (and
      (truck-location ?t ?loc)
      (in-truck ?p ?t)
    )
    :effect (and
      (not (in-truck ?p ?t))
      (package-location ?p ?loc)
    )
  )
)
