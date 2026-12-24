"""MMA-SORT tracker with switches.

update() follows MASORT.update() in the authors' repo/tracker/ma_sort_event.py and
ma_sort2_event.py (MMA-SORT, see repo/LICENSE and NOTICE.md). Changed: one version for both
cameras, and the parts listed in systems.py can be switched off. Everything else is imported
from the authors' files. With every system on, the original classes are used, not this one.
"""
import copy

import numpy as np


class LastBox:
    """Takes the place of the Kalman filter: the predicted box is the last observed box."""

    def initiate(self, box):
        return np.concatenate([box, np.zeros(4)]), np.eye(8)

    def update(self, mean, covariance, box):
        return np.concatenate([box, np.zeros(4)]), covariance


def make_tracker(camera, args, on, frame_rate=30):
    from tracker import ma_sort2_event, ma_sort_event, matching

    mod = ma_sort_event if camera == "rgb" else ma_sort2_event
    Track, State, Base = ((mod.STrack, mod.TrackState, mod.MASORT) if camera == "rgb"
                          else (mod.STrack2, mod.TrackState2, mod.MASORT2))
    args = copy.copy(args)
    args.use_event_3 = "MREID" in on
    if "TB" not in on:
        args.track_buffer = 30

    class Switchable(Base):
        def __init__(self):
            super().__init__(args, frame_rate=frame_rate)
            if "KF" not in on:
                self.kalman_filter = LastBox()

        def new_detections(self, dets, scores, img, img_event):
            app = event = [None] * len(dets)
            if len(dets) and "MREID" in on:
                crops, crops_event = mod.get_crops2(img_rgb=img, img_event=img_event, dets=dets)
                event = self.encoder_event(crops_event)
            elif len(dets):
                crops = mod.get_crops(img, dets)
            if len(dets) and "AREID" in on:
                app = self.encoder(crops)
            return [Track(Track.tlbr_to_tlwh(b), s, f, e, use_recent=self.use_recent) for b, s, f, e in zip(dets, scores, app, event)]

        def update(self, output_results, img, img_event=None):
            self.frame_id += 1
            activated, refound, lost, removed = [], [], [], []
            scores = output_results[:, 4] * output_results[:, 5]
            keep = scores > args.track_high_thresh
            detections = self.new_detections(output_results[:, :4][keep], scores[keep], img, img_event)
            unconfirmed = [t for t in self.tracked_stracks if not t.is_activated]
            pool = mod.joint_stracks([t for t in self.tracked_stracks if t.is_activated], self.lost_stracks)
            if "KF" in on:
                Track.multi_predict(pool)

            def accept(track, det):
                if track.state == State.Tracked:
                    track.update(det, self.frame_id)
                    activated.append(track)
                else:
                    track.re_activate(det, self.frame_id, new_id=False)
                    refound.append(track)

            # stage 1: box overlap and appearance
            if "A1" in on:
                iou = matching.iou_distance(pool, detections)
                far = iou > self.proximity_thresh
                dists = matching.fuse_score(iou, detections)
                if "AREID" in on:
                    emb = matching.embedding_distance(pool, detections)
                    emb[emb > self.appearance_thresh] = 1.0
                    emb[far] = 1.0
                    dists = np.minimum(dists, emb)
                matches, u_track, u_det = matching.linear_assignment(dists, thresh=args.match_thresh)
                for t, d in matches:
                    accept(pool[t], detections[d])
                pool, detections = [pool[i] for i in u_track], [detections[i] for i in u_det]

            # stage 2: appearance only
            if "A2" in on:
                emb = matching.embedding_distance(pool, detections)
                emb[emb > self.appearance_thresh] = 1.0
                matches, u_track, u_det = matching.linear_assignment(emb, thresh=0.5)
                for t, d in matches:
                    accept(pool[t], detections[d])
                pool, detections = [pool[i] for i in u_track], [detections[i] for i in u_det]
            for track in pool:
                if track.state != State.Lost:
                    track.mark_lost()
                    lost.append(track)

            # stage 3: confirm the tracks that started on the frame before
            iou = matching.iou_distance(unconfirmed, detections)
            cost = np.zeros_like(iou)
            if "A3" in on and "AREID" in on:
                cost = matching.embedding_distance(unconfirmed, detections)
                cost[cost > self.appearance_thresh] = 1.0
            if "A3" in on and "MREID" in on:
                motion = matching.motion_distance(unconfirmed, detections)
                motion[motion > self.event_thresh] = 1.0
                cost = np.maximum(cost, motion)
            if "A3" not in on or not {"AREID", "MREID"} & set(on):
                cost = iou.copy()
            cost[iou > self.proximity_thresh] = 1.0
            matches, u_new, u_det = matching.linear_assignment(cost, thresh=0.7)
            for t, d in matches:
                unconfirmed[t].update(detections[d], self.frame_id)
                activated.append(unconfirmed[t])
            for t in u_new:
                unconfirmed[t].mark_removed()
                removed.append(unconfirmed[t])

            # new tracks, old tracks
            for i in u_det:
                if detections[i].score >= self.new_track_thresh:
                    detections[i].activate(self.kalman_filter, self.frame_id)
                    activated.append(detections[i])
            for track in self.lost_stracks:
                if self.frame_id - track.end_frame > self.max_time_lost:
                    track.mark_removed()
                    removed.append(track)
            self.tracked_stracks = [t for t in self.tracked_stracks if t.state == State.Tracked]
            self.tracked_stracks = mod.joint_stracks(self.tracked_stracks, activated)
            self.tracked_stracks = mod.joint_stracks(self.tracked_stracks, refound)
            self.lost_stracks = mod.sub_stracks(self.lost_stracks, self.tracked_stracks)
            self.lost_stracks.extend(lost)
            self.lost_stracks = mod.sub_stracks(self.lost_stracks, self.removed_stracks)
            self.removed_stracks.extend(removed)
            self.tracked_stracks, self.lost_stracks = mod.remove_duplicate_stracks(self.tracked_stracks, self.lost_stracks)
            return list(self.tracked_stracks)

    return Switchable()
